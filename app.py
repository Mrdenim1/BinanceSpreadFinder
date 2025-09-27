import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import time
import json
from binance_p2p_scanner import BinanceP2PScanner
from data_manager import DataManager

# Initialize session state
if 'scanner' not in st.session_state:
    st.session_state.scanner = BinanceP2PScanner()
    st.session_state.data_manager = DataManager()
    st.session_state.scanning_active = False
    st.session_state.followed_offers = []
    st.session_state.last_scan_time = None
    st.session_state.alerts_enabled = False
    st.session_state.alert_threshold_min = 0.5  # Minimum spread % to trigger alert
    st.session_state.alert_threshold_max = 5.0  # Maximum spread % to trigger alert
    st.session_state.alert_history = []  # Store alert history
    st.session_state.selected_asset = 'USDT'  # Selected cryptocurrency
    st.session_state.selected_fiat = 'PEN'  # Selected fiat currency

def check_alert_thresholds(spread_data):
    """Check if spread data triggers any alerts"""
    if not st.session_state.alerts_enabled:
        return
    
    spread_percentage = spread_data['spread_percentage']
    
    # Check if spread is within alert range
    if (st.session_state.alert_threshold_min <= spread_percentage <= st.session_state.alert_threshold_max):
        alert = {
            'timestamp': datetime.now(),
            'spread_percentage': spread_percentage,
            'buy_price': spread_data['buy_offer']['price'],
            'sell_price': spread_data['sell_offer']['price'],
            'buy_trader': spread_data['buy_offer']['trader'],
            'sell_trader': spread_data['sell_offer']['trader'],
            'type': 'spread_alert'
        }
        
        # Add to alert history (keep last 50 alerts)
        st.session_state.alert_history.insert(0, alert)
        if len(st.session_state.alert_history) > 50:
            st.session_state.alert_history = st.session_state.alert_history[:50]
        
        # Show notification with currency pair info
        pair = spread_data.get('pair', 'USDT/PEN')
        fiat_symbol = spread_data.get('fiat', 'PEN')
        st.success(f"🚨 SPREAD ALERT! {spread_percentage:.3f}% spread detected in {pair} - Buy: {fiat_symbol} {spread_data['buy_offer']['price']:.4f}, Sell: {fiat_symbol} {spread_data['sell_offer']['price']:.4f}")

def perform_scan():
    """Perform a single scan and update data"""
    try:
        # Get selected currency pair
        asset = st.session_state.selected_asset
        fiat = st.session_state.selected_fiat
        
        # Scan for buy and sell offers
        buy_offers = st.session_state.scanner.get_p2p_offers('BUY', asset=asset, fiat=fiat)
        sell_offers = st.session_state.scanner.get_p2p_offers('SELL', asset=asset, fiat=fiat)
        
        # Calculate spreads and find best offers
        best_spread = st.session_state.scanner.calculate_best_spread(buy_offers, sell_offers, asset=asset, fiat=fiat)
        
        if best_spread:
            # Store data
            st.session_state.data_manager.add_spread_data(best_spread)
            st.session_state.last_scan_time = datetime.now()
            
            # Check for alerts
            check_alert_thresholds(best_spread)
        
        # Update followed offers status
        update_followed_offers_status(buy_offers + sell_offers)
        
        return True
    except Exception as e:
        st.error(f"Error during scanning: {str(e)}")
        return False

def update_followed_offers_status(current_offers):
    """Update the status of followed offers"""
    current_offer_ids = {offer['adv']['advNo'] for offer in current_offers}
    
    for followed_offer in st.session_state.followed_offers:
        if followed_offer['id'] in current_offer_ids:
            followed_offer['status'] = 'Active'
            followed_offer['last_seen'] = datetime.now()
        else:
            followed_offer['status'] = 'Inactive'

def add_to_followed(offer_data):
    """Add an offer to the followed list"""
    offer_id = offer_data['adv']['advNo']
    
    # Check if already following
    if not any(f['id'] == offer_id for f in st.session_state.followed_offers):
        followed_offer = {
            'id': offer_id,
            'trader': offer_data['advertiser']['nickName'],
            'type': offer_data['adv']['tradeType'],
            'price': float(offer_data['adv']['price']),
            'amount': offer_data['adv']['surplusAmount'],
            'status': 'Active',
            'added_time': datetime.now(),
            'last_seen': datetime.now(),
            'link': f"https://p2p.binance.com/trade/{offer_data['adv']['tradeType'].lower()}/{offer_data['adv']['asset']}?fiat={offer_data['adv']['fiatUnit']}&payment={','.join([p['identifier'] for p in offer_data['adv']['tradeMethods']])}"
        }
        st.session_state.followed_offers.append(followed_offer)
        st.success(f"Added offer {offer_id} to followed list!")

# Page configuration
st.set_page_config(
    page_title="Binance P2P Multi-Pair Monitor",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Main title with current pair
current_pair = f"{st.session_state.selected_asset}/{st.session_state.selected_fiat}"
st.title(f"💰 Binance P2P Monitor - {current_pair}")

# Sidebar controls
with st.sidebar:
    st.header("🔧 Controls")
    
    # Currency Pair Selection
    st.subheader("💱 Currency Pair")
    
    # Get supported pairs
    supported_pairs = st.session_state.scanner.get_supported_pairs()
    
    col1, col2 = st.columns(2)
    with col1:
        st.session_state.selected_asset = st.selectbox(
            "Crypto:",
            supported_pairs['assets'],
            index=supported_pairs['assets'].index(st.session_state.selected_asset),
            help="Select cryptocurrency to monitor"
        )
    
    with col2:
        st.session_state.selected_fiat = st.selectbox(
            "Fiat:",
            supported_pairs['fiats'],
            index=supported_pairs['fiats'].index(st.session_state.selected_fiat),
            help="Select fiat currency to monitor"
        )
    
    # Show current pair selection
    st.info(f"🎯 Current pair: {st.session_state.selected_asset}/{st.session_state.selected_fiat}")
    
    st.divider()
    
    # Auto-scanning controls
    monitoring_interval = st.selectbox(
        "Auto-scan interval:",
        ["Disabled", "20 seconds", "30 seconds", "1 minute", "2 minutes"],
        index=1 if st.session_state.scanning_active else 0
    )
    
    # Update scanning state based on selection
    st.session_state.scanning_active = monitoring_interval != "Disabled"
    
    # Auto-scan logic
    if st.session_state.scanning_active:
        # Check if it's time for next scan
        interval_seconds = {
            "20 seconds": 20,
            "30 seconds": 30, 
            "1 minute": 60,
            "2 minutes": 120
        }.get(monitoring_interval, 20)
        
        # Initialize or check last auto scan time
        if 'last_auto_scan' not in st.session_state:
            st.session_state.last_auto_scan = datetime.now() - timedelta(seconds=interval_seconds)
        
        time_since_last = (datetime.now() - st.session_state.last_auto_scan).total_seconds()
        
        if time_since_last >= interval_seconds:
            with st.spinner(f"Auto-scanning... (every {monitoring_interval})"):
                if perform_scan():
                    st.session_state.last_auto_scan = datetime.now()
                    st.success(f"Auto-scan completed! Next scan in {monitoring_interval}")
            st.rerun()
    
    # Status indicators
    st.header("📊 Status")
    if st.session_state.scanning_active:
        st.success("🟢 Auto-scanning Active")
        if 'last_auto_scan' in st.session_state:
            time_since = (datetime.now() - st.session_state.last_auto_scan).total_seconds()
            st.info(f"⏱️ Last auto-scan: {int(time_since)}s ago")
    else:
        st.info("⏸️ Auto-scanning Disabled")
    
    if st.session_state.last_scan_time:
        st.info(f"📊 Last manual scan: {st.session_state.last_scan_time.strftime('%H:%M:%S')}")
    
    # Data statistics
    total_records = len(st.session_state.data_manager.spread_history)
    if total_records > 0:
        st.metric("Total Spreads Recorded", total_records)
    
    # Alert Configuration
    st.header("🚨 Alert Settings")
    st.session_state.alerts_enabled = st.checkbox(
        "Enable Spread Alerts",
        value=st.session_state.alerts_enabled,
        help="Get notified when spreads meet your criteria"
    )
    
    if st.session_state.alerts_enabled:
        st.session_state.alert_threshold_min = st.number_input(
            "Minimum Spread % for Alert:",
            min_value=0.0,
            max_value=10.0,
            value=st.session_state.alert_threshold_min,
            step=0.1,
            format="%.1f",
            help="Alert when spread is at least this percentage"
        )
        
        st.session_state.alert_threshold_max = st.number_input(
            "Maximum Spread % for Alert:",
            min_value=st.session_state.alert_threshold_min,
            max_value=20.0,
            value=st.session_state.alert_threshold_max,
            step=0.1,
            format="%.1f",
            help="Alert when spread is at most this percentage"
        )
        
        st.info(f"🎯 Alert range: {st.session_state.alert_threshold_min:.1f}% - {st.session_state.alert_threshold_max:.1f}%")
        
        # Alert history summary
        if st.session_state.alert_history:
            recent_alerts = len([a for a in st.session_state.alert_history if (datetime.now() - a['timestamp']).total_seconds() < 3600])
            st.metric("Alerts (Last Hour)", recent_alerts)
    
    # Manual scan button
    if st.button("🔄 Manual Scan"):
        with st.spinner("Scanning..."):
            if perform_scan():
                st.success("Manual scan completed!")
            else:
                st.warning("Scan failed or no spreads found")
        st.rerun()

# Main content tabs
tab1, tab2, tab3, tab4 = st.tabs(["📈 Current Best Offers", "📊 Spread Analytics", "👀 Followed Offers", "🔍 Market Overview"])

with tab1:
    current_pair = f"{st.session_state.selected_asset}/{st.session_state.selected_fiat}"
    st.header(f"🎯 Current Best Spreads - {current_pair}")
    
    # Get latest spread data
    latest_spreads = st.session_state.data_manager.get_latest_spreads(limit=10)
    
    if latest_spreads:
        # Convert to DataFrame for display
        df_spreads = pd.DataFrame(latest_spreads)
        
        # Format the data for display
        display_data = []
        for _, row in df_spreads.iterrows():
            spread_data = row['spread_data']
            # Get currency symbol for display
            fiat_symbol = spread_data.get('fiat', 'PEN')
            pair_info = spread_data.get('pair', 'USDT/PEN')
            
            display_data.append({
                'Time': pd.to_datetime(row['timestamp']).strftime('%H:%M:%S'),
                'Pair': pair_info,
                'Buy Price': f"{fiat_symbol} {spread_data['buy_offer']['price']:.4f}",
                'Sell Price': f"{fiat_symbol} {spread_data['sell_offer']['price']:.4f}",
                'Spread %': f"{spread_data['spread_percentage']:.3f}%",
                'Buy Trader': spread_data['buy_offer']['trader'],
                'Sell Trader': spread_data['sell_offer']['trader'],
                'Buy Amount': spread_data['buy_offer']['amount'],
                'Sell Amount': spread_data['sell_offer']['amount']
            })
        
        df_display = pd.DataFrame(display_data)
        
        # Display with styling
        st.dataframe(
            df_display,
            width='stretch',
            hide_index=True
        )
        
        # Action buttons for latest offers
        if len(latest_spreads) > 0:
            latest = latest_spreads[0]
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                if st.button("🔗 View Buy Offer", key="view_buy"):
                    st.write(f"[Open Buy Offer]({latest['spread_data']['buy_offer']['link']})")
            
            with col2:
                if st.button("🔗 View Sell Offer", key="view_sell"):
                    st.write(f"[Open Sell Offer]({latest['spread_data']['sell_offer']['link']})")
            
            with col3:
                st.info("💡 Follow feature will be available in next update")
            
            with col4:
                st.info("💡 Link opens in new tab when clicked")
    else:
        st.info("No spread data available. Start monitoring to see results!")

with tab2:
    current_pair = f"{st.session_state.selected_asset}/{st.session_state.selected_fiat}"
    st.header(f"📊 Spread Analytics - {current_pair}")
    
    # Time range selector
    time_range = st.selectbox(
        "Select time range:",
        ["Last Hour", "Last 6 Hours", "Last 24 Hours", "Last Week"]
    )
    
    # Calculate time delta
    time_deltas = {
        "Last Hour": timedelta(hours=1),
        "Last 6 Hours": timedelta(hours=6),
        "Last 24 Hours": timedelta(days=1),
        "Last Week": timedelta(weeks=1)
    }
    
    since_time = datetime.now() - time_deltas[time_range]
    spread_data = st.session_state.data_manager.get_spreads_since(since_time)
    
    if spread_data:
        df_analytics = pd.DataFrame(spread_data)
        
        # Extract spread percentages and timestamps
        df_analytics['timestamp'] = pd.to_datetime(df_analytics['timestamp'], errors='coerce')
        df_analytics['spread_pct'] = df_analytics['spread_data'].apply(lambda x: x['spread_percentage'])
        df_analytics['hour'] = df_analytics['timestamp'].dt.hour
        
        # Create hourly aggregation
        hourly_stats = df_analytics.groupby('hour')['spread_pct'].agg(['mean', 'max', 'min', 'count']).reset_index()
        
        # Spread over time chart
        fig_timeline = px.line(
            df_analytics,
            x='timestamp',
            y='spread_pct',
            title='Spread Percentage Over Time',
            labels={'spread_pct': 'Spread %', 'timestamp': 'Time'}
        )
        fig_timeline.update_layout(height=400)
        st.plotly_chart(fig_timeline, width='stretch')
        
        # Hourly statistics
        col1, col2 = st.columns(2)
        
        with col1:
            fig_hourly = px.bar(
                hourly_stats,
                x='hour',
                y='mean',
                title='Average Spread by Hour',
                labels={'mean': 'Average Spread %', 'hour': 'Hour of Day'}
            )
            fig_hourly.update_layout(height=400)
            st.plotly_chart(fig_hourly, width='stretch')
        
        with col2:
            # Summary statistics
            st.subheader("📊 Summary Statistics")
            avg_spread = df_analytics['spread_pct'].mean()
            max_spread = df_analytics['spread_pct'].max()
            min_spread = df_analytics['spread_pct'].min()
            total_scans = len(df_analytics)
            
            st.metric("Average Spread", f"{avg_spread:.3f}%")
            st.metric("Maximum Spread", f"{max_spread:.3f}%")
            st.metric("Minimum Spread", f"{min_spread:.3f}%")
            st.metric("Total Scans", total_scans)
        
        # Data Export Section
        st.subheader("📥 Export Historical Data")
        export_col1, export_col2, export_col3 = st.columns([2, 2, 2])
        
        with export_col1:
            export_hours = st.selectbox(
                "Export data from last:",
                [1, 6, 12, 24, 48, 72, 168],  # 1h to 1 week
                index=3,  # Default to 24 hours
                format_func=lambda x: f"{x} hours" if x < 24 else f"{x//24} days"
            )
        
        with export_col2:
            if st.button("📊 Export Range", key="export_range"):
                try:
                    with st.spinner("Preparing export..."):
                        since_time = datetime.now() - timedelta(hours=export_hours)
                        data_to_export = st.session_state.data_manager.get_spreads_since(since_time)
                        
                        if data_to_export:
                            # Generate CSV in memory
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
                            
                            df_export = pd.DataFrame(flattened_data)
                            csv_data = df_export.to_csv(index=False).encode('utf-8')
                            
                            # Store in session state to persist across reruns
                            st.session_state.csv_export_data = csv_data
                            st.session_state.csv_export_filename = f"binance_p2p_spreads_{export_hours}h_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
                            st.session_state.csv_export_records = len(data_to_export)
                            
                            st.success(f"✅ Export ready! {len(data_to_export)} records prepared")
                        else:
                            st.warning("No data to export for the selected time range")
                        
                except Exception as e:
                    st.error(f"Export failed: {str(e)}")
        
        with export_col3:
            if st.button("📊 Export All Data", key="export_all"):
                try:
                    with st.spinner("Preparing full export..."):
                        all_data = st.session_state.data_manager.spread_history
                        
                        if all_data:
                            # Generate CSV in memory
                            flattened_data = []
                            for record in all_data:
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
                            
                            df_export = pd.DataFrame(flattened_data)
                            csv_data = df_export.to_csv(index=False).encode('utf-8')
                            
                            # Store in session state to persist across reruns
                            st.session_state.csv_export_data = csv_data
                            st.session_state.csv_export_filename = f"binance_p2p_spreads_all_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
                            st.session_state.csv_export_records = len(all_data)
                            
                            st.success(f"✅ Full export ready! {len(all_data)} total records prepared")
                        else:
                            st.info("No historical data available to export")
                        
                except Exception as e:
                    st.error(f"Export failed: {str(e)}")
        
        # Download button - persists across reruns if data is available
        if 'csv_export_data' in st.session_state and st.session_state.csv_export_data:
            col1, col2, col3 = st.columns([2, 3, 1])
            with col2:
                st.download_button(
                    label=f"📥 Download CSV ({st.session_state.csv_export_records} records)",
                    data=st.session_state.csv_export_data,
                    file_name=st.session_state.csv_export_filename,
                    mime="text/csv",
                    key="download_csv_persistent"
                )
            with col3:
                if st.button("🗑️ Clear", key="clear_export"):
                    # Clear export data
                    if 'csv_export_data' in st.session_state:
                        del st.session_state.csv_export_data
                    if 'csv_export_filename' in st.session_state:
                        del st.session_state.csv_export_filename
                    if 'csv_export_records' in st.session_state:
                        del st.session_state.csv_export_records
                    st.rerun()
    else:
        st.info("No data available for the selected time range.")
        
        # Export options always available
        st.subheader("📥 Export Options")
        export_col1, export_col2 = st.columns(2)
        
        with export_col1:
            if st.button("📊 Export All Historical Data", key="export_all_fallback"):
                try:
                    total_records = len(st.session_state.data_manager.spread_history)
                    if total_records > 0:
                        with st.spinner("Preparing full export..."):
                            all_data = st.session_state.data_manager.spread_history
                            
                            # Generate CSV in memory
                            flattened_data = []
                            for record in all_data:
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
                            
                            df_export = pd.DataFrame(flattened_data)
                            csv_data = df_export.to_csv(index=False).encode('utf-8')
                            
                            # Store in session state
                            st.session_state.csv_export_data = csv_data
                            st.session_state.csv_export_filename = f"binance_p2p_spreads_all_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
                            st.session_state.csv_export_records = total_records
                            
                            st.success(f"✅ Full export ready! {total_records} total records prepared")
                    else:
                        st.info("No historical data available to export")
                except Exception as e:
                    st.error(f"Export failed: {str(e)}")
        
        # Download button for this case too  
        if 'csv_export_data' in st.session_state and st.session_state.csv_export_data:
            download_col, clear_col = st.columns([3, 1])
            with download_col:
                st.download_button(
                    label=f"📥 Download CSV ({st.session_state.csv_export_records} records)",
                    data=st.session_state.csv_export_data,
                    file_name=st.session_state.csv_export_filename,
                    mime="text/csv",
                    key="download_csv_fallback"
                )
            with clear_col:
                if st.button("🗑️ Clear", key="clear_export_fallback"):
                    # Clear export data
                    if 'csv_export_data' in st.session_state:
                        del st.session_state.csv_export_data
                    if 'csv_export_filename' in st.session_state:
                        del st.session_state.csv_export_filename
                    if 'csv_export_records' in st.session_state:
                        del st.session_state.csv_export_records
                    st.rerun()

with tab3:
    st.header("👀 Followed Offers")
    
    # Alert History Section
    if st.session_state.alerts_enabled and st.session_state.alert_history:
        st.subheader("🚨 Recent Alert History")
        
        # Convert alerts to DataFrame for display
        alert_data = []
        for alert in st.session_state.alert_history[:10]:  # Show last 10 alerts
            alert_data.append({
                'Time': alert['timestamp'].strftime('%Y-%m-%d %H:%M:%S'),
                'Spread %': f"{alert['spread_percentage']:.3f}%",
                'Buy Price': f"S/ {alert['buy_price']:.4f}",
                'Sell Price': f"S/ {alert['sell_price']:.4f}",
                'Buy Trader': alert['buy_trader'][:15] + "..." if len(alert['buy_trader']) > 15 else alert['buy_trader'],
                'Sell Trader': alert['sell_trader'][:15] + "..." if len(alert['sell_trader']) > 15 else alert['sell_trader']
            })
        
        if alert_data:
            alert_df = pd.DataFrame(alert_data)
            st.dataframe(alert_df, width='stretch', hide_index=True)
            
            # Alert statistics
            col1, col2, col3 = st.columns(3)
            with col1:
                total_alerts = len(st.session_state.alert_history)
                st.metric("Total Alerts", total_alerts)
            with col2:
                recent_alerts = len([a for a in st.session_state.alert_history if (datetime.now() - a['timestamp']).total_seconds() < 3600])
                st.metric("Last Hour", recent_alerts)
            with col3:
                if st.button("🗑️ Clear Alert History", key="clear_alerts"):
                    st.session_state.alert_history = []
                    st.success("Alert history cleared!")
                    st.rerun()
        
        st.divider()
    elif st.session_state.alerts_enabled:
        st.info("📢 Alerts are enabled but no alerts have been triggered yet. Adjust your threshold settings in the sidebar if needed.")
        st.divider()
    
    if st.session_state.followed_offers:
        # Convert followed offers to DataFrame
        followed_df = pd.DataFrame(st.session_state.followed_offers)
        
        # Format for display
        followed_display = followed_df.copy()
        followed_display['Price'] = followed_display['price'].apply(lambda x: f"S/ {x:.4f}")
        followed_display['Added'] = followed_display['added_time'].dt.strftime('%Y-%m-%d %H:%M')
        followed_display['Last Seen'] = followed_display['last_seen'].dt.strftime('%Y-%m-%d %H:%M')
        
        # Display columns
        display_cols = ['id', 'trader', 'type', 'Price', 'amount', 'status', 'Added', 'Last Seen']
        st.dataframe(
            followed_display[display_cols],
            width='stretch',
            hide_index=True
        )
        
        # Status summary
        col1, col2, col3 = st.columns(3)
        active_count = sum(1 for offer in st.session_state.followed_offers if offer['status'] == 'Active')
        inactive_count = len(st.session_state.followed_offers) - active_count
        
        with col1:
            st.metric("Total Followed", len(st.session_state.followed_offers))
        with col2:
            st.metric("Active", active_count, delta=None, delta_color="normal")
        with col3:
            st.metric("Inactive", inactive_count, delta=None, delta_color="inverse")
        
        # Remove offers section
        st.subheader("🗑️ Manage Followed Offers")
        if st.session_state.followed_offers:
            offer_to_remove = st.selectbox(
                "Select offer to remove:",
                options=range(len(st.session_state.followed_offers)),
                format_func=lambda x: f"{st.session_state.followed_offers[x]['id']} - {st.session_state.followed_offers[x]['trader']}"
            )
            
            col1, col2 = st.columns([1, 4])
            with col1:
                if st.button("🗑️ Remove"):
                    removed_offer = st.session_state.followed_offers.pop(offer_to_remove)
                    st.success(f"Removed offer {removed_offer['id']}")
                    st.rerun()
            
            with col2:
                if st.button("🗑️ Clear All"):
                    st.session_state.followed_offers.clear()
                    st.success("Cleared all followed offers")
                    st.rerun()
    else:
        st.info("No offers being followed. Add offers from the 'Current Best Offers' tab.")

with tab4:
    current_pair = f"{st.session_state.selected_asset}/{st.session_state.selected_fiat}"
    st.header(f"🔍 Market Overview - {current_pair}")
    
    # Real-time market scan
    if st.button("🔄 Refresh Market Data"):
        with st.spinner(f"Fetching current market data for {current_pair}..."):
            try:
                # Use selected currency pair
                asset = st.session_state.selected_asset
                fiat = st.session_state.selected_fiat
                
                buy_offers = st.session_state.scanner.get_p2p_offers('BUY', rows=20, asset=asset, fiat=fiat)
                sell_offers = st.session_state.scanner.get_p2p_offers('SELL', rows=20, asset=asset, fiat=fiat)
                
                if buy_offers and sell_offers:
                    # Process buy offers
                    buy_data = []
                    for offer in buy_offers:
                        buy_data.append({
                            'ID': offer['adv']['advNo'],
                            'Trader': offer['advertiser']['nickName'],
                            'Price': float(offer['adv']['price']),
                            'Amount': offer['adv']['surplusAmount'],
                            'Min': offer['adv']['minSingleTransAmount'],
                            'Max': offer['adv']['dynamicMaxSingleTransAmount'],
                            'Completion': f"{offer['advertiser']['monthOrderCount']}",
                            'Rate': f"{float(offer['advertiser']['monthFinishRate']) * 100:.1f}%"
                        })
                    
                    # Process sell offers
                    sell_data = []
                    for offer in sell_offers:
                        sell_data.append({
                            'ID': offer['adv']['advNo'],
                            'Trader': offer['advertiser']['nickName'],
                            'Price': float(offer['adv']['price']),
                            'Amount': offer['adv']['surplusAmount'],
                            'Min': offer['adv']['minSingleTransAmount'],
                            'Max': offer['adv']['dynamicMaxSingleTransAmount'],
                            'Completion': f"{offer['advertiser']['monthOrderCount']}",
                            'Rate': f"{float(offer['advertiser']['monthFinishRate']) * 100:.1f}%"
                        })
                    
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.subheader("💰 Buy Offers (Highest Prices)")
                        buy_df = pd.DataFrame(buy_data)
                        buy_df = buy_df.sort_values('Price', ascending=False)
                        st.dataframe(buy_df.head(10), width='stretch', hide_index=True)
                    
                    with col2:
                        st.subheader("💸 Sell Offers (Lowest Prices)")
                        sell_df = pd.DataFrame(sell_data)
                        sell_df = sell_df.sort_values('Price', ascending=True)
                        st.dataframe(sell_df.head(10), width='stretch', hide_index=True)
                    
                    # Market statistics
                    st.subheader("📊 Market Statistics")
                    col1, col2, col3, col4 = st.columns(4)
                    
                    with col1:
                        st.metric("Highest Buy Price", f"S/ {max(buy_data, key=lambda x: x['Price'])['Price']:.4f}")
                    with col2:
                        st.metric("Lowest Sell Price", f"S/ {min(sell_data, key=lambda x: x['Price'])['Price']:.4f}")
                    with col3:
                        best_spread = ((min(sell_data, key=lambda x: x['Price'])['Price'] - max(buy_data, key=lambda x: x['Price'])['Price']) / max(buy_data, key=lambda x: x['Price'])['Price']) * 100
                        st.metric("Current Best Spread", f"{best_spread:.3f}%")
                    with col4:
                        st.metric("Total Offers", f"{len(buy_offers) + len(sell_offers)}")
                
            except Exception as e:
                st.error(f"Failed to fetch market data: {str(e)}")

# Auto-refresh for monitoring mode (pause during CSV export)
if st.session_state.scanning_active and 'csv_export_data' not in st.session_state:
    time.sleep(2)  # Brief delay to prevent too rapid refreshing
    st.rerun()
elif st.session_state.scanning_active and 'csv_export_data' in st.session_state:
    st.info("⏸️ Auto-refresh paused - CSV export ready for download")
