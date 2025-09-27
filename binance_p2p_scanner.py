import requests
import json
from datetime import datetime
from typing import List, Dict, Optional

class BinanceP2PScanner:
    """Scanner for Binance P2P market to find crypto/fiat offers and calculate spreads"""
    
    def __init__(self):
        self.base_url = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
        self.headers = {
            'Accept': '*/*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Content-Type': 'application/json',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
    
    def get_p2p_offers(self, trade_type: str = 'BUY', rows: int = 10, asset: str = 'USDT', fiat: str = 'PEN') -> List[Dict]:
        """
        Fetch P2P offers from Binance
        
        Args:
            trade_type: 'BUY' or 'SELL'
            rows: Number of offers to fetch (max 20)
            asset: Cryptocurrency asset (e.g., 'USDT', 'BTC', 'ETH')
            fiat: Fiat currency (e.g., 'PEN', 'USD', 'EUR')
        
        Returns:
            List of offer dictionaries
        """
        payload = {
            "asset": asset,
            "fiat": fiat,
            "merchantCheck": False,
            "page": 1,
            "payTypes": [],
            "publisherType": None,
            "rows": min(rows, 20),  # Binance API limit
            "tradeType": trade_type
        }
        
        try:
            response = requests.post(
                self.base_url,
                headers=self.headers,
                json=payload,
                timeout=10
            )
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('success') and data.get('data'):
                return data['data']
            else:
                print(f"API Error: {data.get('message', 'Unknown error')}")
                return []
                
        except requests.exceptions.RequestException as e:
            print(f"Request error: {str(e)}")
            return []
        except json.JSONDecodeError as e:
            print(f"JSON decode error: {str(e)}")
            return []
        except Exception as e:
            print(f"Unexpected error: {str(e)}")
            return []
    
    def calculate_best_spread(self, buy_offers: List[Dict], sell_offers: List[Dict], asset: str = 'USDT', fiat: str = 'PEN') -> Optional[Dict]:
        """
        Calculate the best spread between buy and sell offers
        
        Args:
            buy_offers: List of buy offers
            sell_offers: List of sell offers
        
        Returns:
            Dictionary with best spread information or None
        """
        if not buy_offers or not sell_offers:
            return None
        
        try:
            # Find highest buy price (best for seller)
            best_buy_offer = max(buy_offers, key=lambda x: float(x['adv']['price']))
            buy_price = float(best_buy_offer['adv']['price'])
            
            # Find lowest sell price (best for buyer)
            best_sell_offer = min(sell_offers, key=lambda x: float(x['adv']['price']))
            sell_price = float(best_sell_offer['adv']['price'])
            
            # Calculate spread percentage
            if buy_price > 0:
                spread_percentage = ((sell_price - buy_price) / buy_price) * 100
            else:
                return None
            
            # Create links to the offers
            buy_link = self._create_offer_link(best_buy_offer)
            sell_link = self._create_offer_link(best_sell_offer)
            
            return {
                'timestamp': datetime.now(),
                'pair': f"{asset}/{fiat}",
                'asset': asset,
                'fiat': fiat,
                'buy_offer': {
                    'id': best_buy_offer['adv']['advNo'],
                    'trader': best_buy_offer['advertiser']['nickName'],
                    'price': buy_price,
                    'amount': best_buy_offer['adv']['surplusAmount'],
                    'min_amount': best_buy_offer['adv']['minSingleTransAmount'],
                    'max_amount': best_buy_offer['adv']['dynamicMaxSingleTransAmount'],
                    'completion_rate': float(best_buy_offer['advertiser']['monthFinishRate']) * 100,
                    'orders_count': best_buy_offer['advertiser']['monthOrderCount'],
                    'link': buy_link
                },
                'sell_offer': {
                    'id': best_sell_offer['adv']['advNo'],
                    'trader': best_sell_offer['advertiser']['nickName'],
                    'price': sell_price,
                    'amount': best_sell_offer['adv']['surplusAmount'],
                    'min_amount': best_sell_offer['adv']['minSingleTransAmount'],
                    'max_amount': best_sell_offer['adv']['dynamicMaxSingleTransAmount'],
                    'completion_rate': float(best_sell_offer['advertiser']['monthFinishRate']) * 100,
                    'orders_count': best_sell_offer['advertiser']['monthOrderCount'],
                    'link': sell_link
                },
                'spread_amount': sell_price - buy_price,
                'spread_percentage': spread_percentage
            }
            
        except (KeyError, ValueError, TypeError) as e:
            print(f"Error calculating spread: {str(e)}")
            return None
    
    def _create_offer_link(self, offer: Dict) -> str:
        """
        Create a direct link to the Binance P2P offer
        
        Args:
            offer: Offer dictionary
        
        Returns:
            Direct link to the offer
        """
        try:
            trade_type = offer['adv']['tradeType'].lower()
            asset = offer['adv']['asset']
            fiat = offer['adv']['fiatUnit']
            adv_no = offer['adv']['advNo']
            
            # Get payment methods
            payment_methods = []
            if 'tradeMethods' in offer['adv']:
                payment_methods = [method['identifier'] for method in offer['adv']['tradeMethods']]
            
            payment_str = ','.join(payment_methods) if payment_methods else ''
            
            # Create the link
            base_link = f"https://p2p.binance.com/trade/{trade_type}/{asset}"
            params = f"?fiat={fiat}&payment={payment_str}&advNo={adv_no}"
            
            return base_link + params
            
        except (KeyError, TypeError) as e:
            print(f"Error creating offer link: {str(e)}")
            return "https://p2p.binance.com/trade/USDT?fiat=PEN"
    
    def get_offer_details(self, adv_no: str) -> Optional[Dict]:
        """
        Get detailed information about a specific offer
        
        Args:
            adv_no: Advertisement number
        
        Returns:
            Offer details or None
        """
        # This would require a different API endpoint for offer details
        # For now, we'll return None as the main search provides sufficient data
        return None
    
    def get_supported_pairs(self) -> Dict[str, List[str]]:
        """Get supported cryptocurrency and fiat currency pairs"""
        return {
            'assets': ['USDT', 'BTC', 'ETH', 'BNB', 'BUSD'],
            'fiats': ['PEN', 'USD', 'EUR', 'ARS', 'BRL', 'COP', 'MXN', 'VES']
        }
    
    def filter_offers_by_criteria(self, offers: List[Dict], 
                                min_amount: Optional[float] = None, 
                                max_amount: Optional[float] = None,
                                min_completion_rate: Optional[float] = None,
                                min_orders: Optional[int] = None) -> List[Dict]:
        """
        Filter offers based on various criteria
        
        Args:
            offers: List of offers to filter
            min_amount: Minimum transaction amount
            max_amount: Maximum transaction amount
            min_completion_rate: Minimum completion rate (0-1)
            min_orders: Minimum number of orders
        
        Returns:
            Filtered list of offers
        """
        filtered_offers = offers
        
        try:
            if min_amount is not None:
                filtered_offers = [
                    offer for offer in filtered_offers
                    if float(offer['adv']['minSingleTransAmount']) <= min_amount
                ]
            
            if max_amount is not None:
                filtered_offers = [
                    offer for offer in filtered_offers
                    if float(offer['adv']['dynamicMaxSingleTransAmount']) >= max_amount
                ]
            
            if min_completion_rate is not None:
                filtered_offers = [
                    offer for offer in filtered_offers
                    if float(offer['advertiser']['monthFinishRate']) >= min_completion_rate
                ]
            
            if min_orders is not None:
                filtered_offers = [
                    offer for offer in filtered_offers
                    if int(offer['advertiser']['monthOrderCount']) >= min_orders
                ]
            
            return filtered_offers
            
        except (KeyError, ValueError, TypeError) as e:
            print(f"Error filtering offers: {str(e)}")
            return offers
