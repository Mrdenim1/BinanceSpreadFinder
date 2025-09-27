import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import json

class DataManager:
    """Manages spread data storage and retrieval for the P2P monitor"""
    
    def __init__(self):
        self.spread_history = []  # In-memory storage for spread data
        self.max_history_size = 10000  # Limit memory usage
    
    def add_spread_data(self, spread_data: Dict) -> None:
        """
        Add new spread data to the history
        
        Args:
            spread_data: Dictionary containing spread information
        """
        try:
            # Create a record with timestamp and spread data
            record = {
                'timestamp': datetime.now(),
                'spread_data': spread_data.copy()
            }
            
            self.spread_history.append(record)
            
            # Limit history size to prevent memory issues
            if len(self.spread_history) > self.max_history_size:
                # Remove oldest 10% of records
                remove_count = self.max_history_size // 10
                self.spread_history = self.spread_history[remove_count:]
                
        except Exception as e:
            print(f"Error adding spread data: {str(e)}")
    
    def get_latest_spreads(self, limit: int = 10) -> List[Dict]:
        """
        Get the most recent spread records
        
        Args:
            limit: Maximum number of records to return
        
        Returns:
            List of recent spread records
        """
        try:
            return sorted(self.spread_history, 
                         key=lambda x: x['timestamp'], 
                         reverse=True)[:limit]
        except Exception as e:
            print(f"Error getting latest spreads: {str(e)}")
            return []
    
    def get_spreads_since(self, since_time: datetime) -> List[Dict]:
        """
        Get spread records since a specific time
        
        Args:
            since_time: Get records after this timestamp
        
        Returns:
            List of spread records
        """
        try:
            return [
                record for record in self.spread_history
                if record['timestamp'] >= since_time
            ]
        except Exception as e:
            print(f"Error getting spreads since {since_time}: {str(e)}")
            return []
    
    def get_hourly_statistics(self, hours_back: int = 24) -> Dict:
        """
        Calculate hourly statistics for spreads
        
        Args:
            hours_back: Number of hours to look back
        
        Returns:
            Dictionary with hourly statistics
        """
        try:
            since_time = datetime.now() - timedelta(hours=hours_back)
            recent_data = self.get_spreads_since(since_time)
            
            if not recent_data:
                return {}
            
            # Convert to DataFrame for easier analysis
            df = pd.DataFrame(recent_data)
            df['hour'] = df['timestamp'].dt.hour
            df['spread_pct'] = df['spread_data'].apply(lambda x: x['spread_percentage'])
            
            # Calculate hourly statistics
            hourly_stats = df.groupby('hour')['spread_pct'].agg([
                'mean', 'median', 'std', 'min', 'max', 'count'
            ]).round(4)
            
            # Convert to dict - the agg result is a DataFrame
            return hourly_stats.to_dict(orient='index')
            
        except Exception as e:
            print(f"Error calculating hourly statistics: {str(e)}")
            return {}
    
    def get_best_spreads(self, hours_back: int = 24, top_n: int = 10) -> List[Dict]:
        """
        Get the best spreads from a time period
        
        Args:
            hours_back: Number of hours to look back
            top_n: Number of top spreads to return
        
        Returns:
            List of best spread records
        """
        try:
            since_time = datetime.now() - timedelta(hours=hours_back)
            recent_data = self.get_spreads_since(since_time)
            
            if not recent_data:
                return []
            
            # Sort by spread percentage (highest first for profitable spreads)
            sorted_spreads = sorted(
                recent_data,
                key=lambda x: x['spread_data']['spread_percentage'],
                reverse=True
            )
            
            return sorted_spreads[:top_n]
            
        except Exception as e:
            print(f"Error getting best spreads: {str(e)}")
            return []
    
    def get_trader_statistics(self, hours_back: int = 24) -> Dict:
        """
        Get statistics about traders appearing in spreads
        
        Args:
            hours_back: Number of hours to look back
        
        Returns:
            Dictionary with trader statistics
        """
        try:
            since_time = datetime.now() - timedelta(hours=hours_back)
            recent_data = self.get_spreads_since(since_time)
            
            if not recent_data:
                return {}
            
            trader_stats = {}
            
            for record in recent_data:
                spread_data = record['spread_data']
                
                # Count buy traders
                buy_trader = spread_data['buy_offer']['trader']
                if buy_trader not in trader_stats:
                    trader_stats[buy_trader] = {'buy_appearances': 0, 'sell_appearances': 0}
                trader_stats[buy_trader]['buy_appearances'] += 1
                
                # Count sell traders
                sell_trader = spread_data['sell_offer']['trader']
                if sell_trader not in trader_stats:
                    trader_stats[sell_trader] = {'buy_appearances': 0, 'sell_appearances': 0}
                trader_stats[sell_trader]['sell_appearances'] += 1
            
            # Calculate total appearances
            for trader, stats in trader_stats.items():
                stats['total_appearances'] = stats['buy_appearances'] + stats['sell_appearances']
            
            return trader_stats
            
        except Exception as e:
            print(f"Error calculating trader statistics: {str(e)}")
            return {}
    
    def export_data_to_csv(self, filename: Optional[str] = None, hours_back: int = 24) -> str:
        """
        Export spread data to CSV file
        
        Args:
            filename: Output filename (optional)
            hours_back: Number of hours of data to export
        
        Returns:
            Filename of exported data
        """
        try:
            if filename is None:
                filename = f"binance_p2p_spreads_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            
            since_time = datetime.now() - timedelta(hours=hours_back)
            data_to_export = self.get_spreads_since(since_time)
            
            if not data_to_export:
                print("No data to export")
                return ""
            
            # Flatten the data for CSV export
            flattened_data = []
            for record in data_to_export:
                spread_data = record['spread_data']
                flat_record = {
                    'timestamp': record['timestamp'],
                    'buy_trader': spread_data['buy_offer']['trader'],
                    'buy_price': spread_data['buy_offer']['price'],
                    'buy_amount': spread_data['buy_offer']['amount'],
                    'buy_completion_rate': spread_data['buy_offer']['completion_rate'],
                    'sell_trader': spread_data['sell_offer']['trader'],
                    'sell_price': spread_data['sell_offer']['price'],
                    'sell_amount': spread_data['sell_offer']['amount'],
                    'sell_completion_rate': spread_data['sell_offer']['completion_rate'],
                    'spread_amount': spread_data['spread_amount'],
                    'spread_percentage': spread_data['spread_percentage']
                }
                flattened_data.append(flat_record)
            
            # Create DataFrame and export
            df = pd.DataFrame(flattened_data)
            df.to_csv(filename, index=False)
            
            print(f"Data exported to {filename}")
            return filename
            
        except Exception as e:
            print(f"Error exporting data: {str(e)}")
            return ""
    
    def clear_old_data(self, hours_to_keep: int = 168) -> int:  # Default: keep 1 week
        """
        Clear old data to manage memory usage
        
        Args:
            hours_to_keep: Number of hours of data to retain
        
        Returns:
            Number of records removed
        """
        try:
            cutoff_time = datetime.now() - timedelta(hours=hours_to_keep)
            original_count = len(self.spread_history)
            
            self.spread_history = [
                record for record in self.spread_history
                if record['timestamp'] >= cutoff_time
            ]
            
            removed_count = original_count - len(self.spread_history)
            print(f"Removed {removed_count} old records")
            
            return removed_count
            
        except Exception as e:
            print(f"Error clearing old data: {str(e)}")
            return 0
    
    def get_summary_statistics(self) -> Dict:
        """
        Get overall summary statistics
        
        Returns:
            Dictionary with summary statistics
        """
        try:
            if not self.spread_history:
                return {}
            
            # Convert to DataFrame for analysis
            df = pd.DataFrame(self.spread_history)
            df['spread_pct'] = df['spread_data'].apply(lambda x: x['spread_percentage'])
            
            stats = {
                'total_records': len(self.spread_history),
                'date_range': {
                    'start': df['timestamp'].min(),
                    'end': df['timestamp'].max()
                },
                'spread_statistics': {
                    'mean': df['spread_pct'].mean(),
                    'median': df['spread_pct'].median(),
                    'std': df['spread_pct'].std(),
                    'min': df['spread_pct'].min(),
                    'max': df['spread_pct'].max(),
                    'q25': df['spread_pct'].quantile(0.25),
                    'q75': df['spread_pct'].quantile(0.75)
                }
            }
            
            return stats
            
        except Exception as e:
            print(f"Error calculating summary statistics: {str(e)}")
            return {}
