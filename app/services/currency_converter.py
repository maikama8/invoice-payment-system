"""Currency conversion service with exchange rate caching."""
from typing import List, Optional, Dict
from decimal import Decimal
from datetime import datetime, timedelta
import requests
from flask import current_app


class CurrencyConverter:
    """Manages currency conversion with exchange rate caching.
    
    Provides methods for fetching exchange rates from an external API,
    converting amounts between currencies, and caching rates to minimize API calls.
    """
    
    # Supported currency codes
    SUPPORTED_CURRENCIES = ['NGN', 'USD', 'EUR', 'GBP']
    
    # Cache storage: {(from_currency, to_currency): {'rate': Decimal, 'timestamp': datetime}}
    _rate_cache: Dict[tuple, Dict] = {}
    
    # Cache duration in seconds (1 hour)
    CACHE_DURATION = 3600
    
    def get_exchange_rate(self, from_currency: str, to_currency: str) -> Decimal:
        """Fetch current exchange rate with caching.
        
        Args:
            from_currency: Source currency code (e.g., 'USD')
            to_currency: Target currency code (e.g., 'NGN')
            
        Returns:
            Exchange rate as Decimal
            
        Raises:
            ValueError: If currency codes are invalid or unsupported
            RuntimeError: If exchange rate API is unavailable
        """
        # Normalize currency codes
        from_currency = from_currency.upper().strip()
        to_currency = to_currency.upper().strip()
        
        # Validate currency codes
        if from_currency not in self.SUPPORTED_CURRENCIES:
            raise ValueError(f"Unsupported currency: {from_currency}")
        
        if to_currency not in self.SUPPORTED_CURRENCIES:
            raise ValueError(f"Unsupported currency: {to_currency}")
        
        # Same currency conversion
        if from_currency == to_currency:
            return Decimal('1.0')
        
        # Check cache first
        cache_key = (from_currency, to_currency)
        cached_rate = self._get_cached_rate(cache_key)
        
        if cached_rate is not None:
            return cached_rate
        
        # Fetch from API
        try:
            rate = self._fetch_rate_from_api(from_currency, to_currency)
            
            # Cache the rate
            self._cache_rate(cache_key, rate)
            
            return rate
            
        except Exception as e:
            # If API fails, check if we have an expired cache entry we can use
            if cache_key in self._rate_cache:
                # Use stale cache as fallback
                return self._rate_cache[cache_key]['rate']
            
            # No cache available, raise error
            raise RuntimeError(
                f"Exchange rate API unavailable and no cached rate found: {str(e)}"
            )
    
    def convert_amount(
        self,
        amount: Decimal,
        from_currency: str,
        to_currency: str
    ) -> Decimal:
        """Convert an amount between currencies.
        
        Args:
            amount: Amount to convert
            from_currency: Source currency code
            to_currency: Target currency code
            
        Returns:
            Converted amount as Decimal with 2 decimal places
            
        Raises:
            ValueError: If amount is negative or currency codes are invalid
            RuntimeError: If exchange rate API is unavailable
        """
        # Validate amount
        if not isinstance(amount, Decimal):
            try:
                amount = Decimal(str(amount))
            except (ValueError, TypeError) as e:
                raise ValueError(f"Invalid amount: {str(e)}")
        
        if amount < 0:
            raise ValueError("Amount cannot be negative")
        
        # Get exchange rate
        rate = self.get_exchange_rate(from_currency, to_currency)
        
        # Convert and round to 2 decimal places for financial precision
        converted = amount * rate
        return converted.quantize(Decimal('0.01'))
    
    def get_supported_currencies(self) -> List[str]:
        """Return list of supported currency codes.
        
        Returns:
            List of supported currency code strings
        """
        return self.SUPPORTED_CURRENCIES.copy()
    
    def _get_cached_rate(self, cache_key: tuple) -> Optional[Decimal]:
        """Get exchange rate from cache if not expired.
        
        Args:
            cache_key: Tuple of (from_currency, to_currency)
            
        Returns:
            Cached rate as Decimal if valid, None if expired or not found
        """
        if cache_key not in self._rate_cache:
            return None
        
        cached_entry = self._rate_cache[cache_key]
        cache_age = (datetime.now() - cached_entry['timestamp']).total_seconds()
        
        # Check if cache is still valid (within 1 hour)
        if cache_age < self.CACHE_DURATION:
            return cached_entry['rate']
        
        return None
    
    def _cache_rate(self, cache_key: tuple, rate: Decimal) -> None:
        """Store exchange rate in cache with timestamp.
        
        Args:
            cache_key: Tuple of (from_currency, to_currency)
            rate: Exchange rate to cache
        """
        self._rate_cache[cache_key] = {
            'rate': rate,
            'timestamp': datetime.now()
        }
    
    def _fetch_rate_from_api(self, from_currency: str, to_currency: str) -> Decimal:
        """Fetch exchange rate from external API.
        
        Args:
            from_currency: Source currency code
            to_currency: Target currency code
            
        Returns:
            Exchange rate as Decimal
            
        Raises:
            RuntimeError: If API request fails
        """
        # Get API configuration
        api_url = current_app.config.get('CURRENCY_API_URL')
        api_key = current_app.config.get('CURRENCY_API_KEY')
        
        if not api_url:
            raise RuntimeError("CURRENCY_API_URL not configured")
        
        try:
            # Build API URL - using exchangerate-api.com format
            # The base URL should be like: https://api.exchangerate-api.com/v4/latest/{base_currency}
            # Replace the base currency in the URL
            if '{base}' in api_url or 'latest/' in api_url:
                # Handle template URL or URL with base currency
                base_url = api_url.replace('{base}', from_currency)
                if 'latest/' in base_url and not base_url.endswith(from_currency):
                    # Replace the currency after 'latest/'
                    parts = base_url.split('latest/')
                    base_url = f"{parts[0]}latest/{from_currency}"
            else:
                # Assume URL ends with base currency
                base_url = api_url.rsplit('/', 1)[0] + f'/{from_currency}'
            
            # Add API key if provided (some APIs require it)
            params = {}
            if api_key:
                params['apikey'] = api_key
            
            # Make API request with timeout
            response = requests.get(base_url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            # Extract exchange rate from response
            # exchangerate-api.com format: {"rates": {"USD": 1.0, "EUR": 0.85, ...}}
            if 'rates' in data and to_currency in data['rates']:
                rate = Decimal(str(data['rates'][to_currency]))
                return rate
            else:
                raise RuntimeError(
                    f"Exchange rate for {to_currency} not found in API response"
                )
                
        except requests.exceptions.Timeout:
            raise RuntimeError("Exchange rate API request timed out")
        except requests.exceptions.ConnectionError:
            raise RuntimeError("Failed to connect to exchange rate API")
        except requests.exceptions.HTTPError as e:
            raise RuntimeError(f"Exchange rate API returned error: {e.response.status_code}")
        except (KeyError, ValueError) as e:
            raise RuntimeError(f"Invalid API response format: {str(e)}")
        except Exception as e:
            raise RuntimeError(f"Failed to fetch exchange rate: {str(e)}")
    
    def clear_cache(self) -> None:
        """Clear all cached exchange rates.
        
        This method is primarily for testing purposes.
        """
        self._rate_cache.clear()
