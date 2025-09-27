# Overview

This is a Binance P2P market monitoring application built with Streamlit that tracks USDT/PEN trading offers and calculates arbitrage spreads. The application continuously scans Binance's P2P marketplace, identifies the best buy and sell offers, calculates potential profit spreads, and provides real-time monitoring with data visualization capabilities.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Frontend Architecture
- **Streamlit Web Application**: Single-page application providing real-time monitoring interface
- **Interactive Dashboard**: Features data visualization with Plotly charts for spread analysis and offer tracking
- **Session State Management**: Maintains scanning state, followed offers, and scan timing across user interactions

## Backend Architecture
- **Modular Service Design**: Three main components separated for maintainability:
  - `BinanceP2PScanner`: Handles API communication with Binance P2P endpoints
  - `DataManager`: Manages in-memory data storage and retrieval operations
  - `app.py`: Main application orchestrator and UI controller
- **Real-time Data Processing**: Continuous scanning mechanism with configurable intervals
- **Offer Tracking System**: Ability to follow specific offers and monitor their availability status

## Data Storage Solutions
- **In-Memory Storage**: Uses Python lists and dictionaries for temporary data storage
- **Memory Management**: Implements automatic cleanup with configurable history limits (10,000 records max)
- **No Persistent Database**: All data is session-based and resets on application restart

## API Integration Pattern
- **REST API Client**: Custom HTTP client for Binance P2P API with proper headers and payload formatting
- **Error Handling**: Comprehensive exception handling for network failures and API rate limits
- **Request Management**: Implements timeouts and proper HTTP status code handling

## Monitoring and Analysis Features
- **Spread Calculation**: Automated calculation of arbitrage opportunities between buy/sell offers
- **Historical Tracking**: Time-series data collection for trend analysis
- **Offer Status Monitoring**: Real-time tracking of followed offers' availability

# External Dependencies

## Third-Party APIs
- **Binance P2P API**: Primary data source for USDT/PEN trading offers via `https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search`

## Python Libraries
- **Streamlit**: Web application framework for the user interface
- **Pandas**: Data manipulation and analysis for offer processing
- **Plotly**: Interactive data visualization for charts and graphs
- **Requests**: HTTP client library for API communication

## External Services
- **Binance P2P Marketplace**: Real-time trading data source for cryptocurrency peer-to-peer offers
- **No Database Services**: Application uses in-memory storage only
- **No Authentication Services**: Direct API access without user authentication requirements