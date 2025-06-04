import oandapyV20 
import oandapyV20.endpoints as endpoints
import oandapyV20.endpoints.instruments as instruments
from oandapyV20.endpoints.instruments import InstrumentsCandles
from oandapyV20.endpoints.orders import OrderCreate
from oandapyV20.endpoints.orders import OrderDetails
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import time
import sys
import os
import connection
from decimal import Decimal, ROUND_DOWN
import joblib
import sqlite3


class RayOfLight:

    buy_enum = 1
    sell_enum = 2

    buy_current_status = 0
    sell_current_status = 0
    active_order = 0

    total_pip_profit = 0

    takeProfitPips = 8
    stopLossPips = takeProfitPips / 2

    order_status = {
        0 : "DEFAULT",
        1 : "PENDING",
        2 : "COMPLETE",
        3 : "DELETED",
    }

    


    def __init__(self):
        # print(os.getcwd())
        # Set up your OANDA account detail
        self.account_id = connection.oanda_account_id_global  # Access variables using config.VARIABLE_NAME
        self.access_token = connection.oanda_access_token_global
        self.client = oandapyV20.API(access_token=self.access_token)

        # print(dir(connection))
        # Define the currency pair you want to trade
        # self.instrument = connection.currency_pair_global
        # self.pip_value = connection.pip_values[connection.currency_pair_global]
        self.model = joblib.load("trade_direction_model.pkl")
        self.features = ['rsi', 'ema_10', 'ema_30', 'bb_upper', 'bb_lower', 'candle_size', 'price_vs_ema', 'momentum']   

    # Function to get historical data for the currency pair
    def get_historical_data(self, instrument, count=50, granularity='M5'): # jagraj comment : changed granualarity from M1 -> S10
        params = {
            'count': count,
            'granularity': granularity
        }
        # response = client.request(endpoints.Instruments.InstrumentsCandles(instrument=instrument, params=params))
        candles_request  = InstrumentsCandles(instrument=instrument, params=params)
        response = self.client.request(candles_request)
        prices = []
        for candle in response['candles']:
            prices.append({
                'time': candle['time'],
                'volume': candle['volume'],
                'close': float(candle['mid']['c']),
                'high': float(candle['mid']['h']),
                'low': float(candle['mid']['l']),
                'open': float(candle['mid']['o']),
                'complete': candle['complete'],
            })
        return pd.DataFrame(prices)

    # Function to place an order (Buy or Sell)
    def place_order(self,order_type, units, currentprice):
        takeprofit = self.calculateTakeProfit(order_type, self.takeProfitPips, currentprice)
        stoploss = self.calculateStopLoss(order_type, self.stopLossPips, currentprice)
        # print(takeprofit)
        # print(stoploss)
        # print(currentprice)
        # print(currentprice)
        # sys.exit()
        client = oandapyV20.API(access_token=self.access_token)
        data = {
            "order": {
                "units": units,
                "instrument": self.instrument,
                "timeInForce": "FOK",
                "type": "MARKET",
                "positionFill": "DEFAULT",
                "stopLossOnFill": {
                    "price": str(stoploss)  # Stop Loss below market price
                },
                "takeProfitOnFill": {
                    "price": str(takeprofit)  # Take Profit above market price
                }
            }
        }
        print(data)
        if order_type.lower() == 'buy':
            data["order"]["units"] = abs(units)
        elif order_type.lower() == 'sell':
            data["order"]["units"] = -abs(units)

        # response = self.client.request(endpoints.orders.OrderCreate(accountID=self.account_id, data=data))
        response = OrderCreate(accountID=self.account_id, data=data)
        return client.request(response)
        # return response
    
    def calculate_rsi(self, data, period=14):
        delta = data['close'].diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)

        avg_gain = gain.rolling(window=period).mean()
        avg_loss = loss.rolling(window=period).mean()

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))

        return rsi
    
    # def calculate_smma(self, prices, period):
    #     smma = [sum(prices[:period]) / period]  # initial SMA
    #     for i in range(period, len(prices)):
    #         prev_smma = smma[-1]
    #         new_smma = (prev_smma * (period - 1) + prices[i]) / period
    #         smma.append(new_smma)
    #     return smma
    
    def calculate_smma(self, prices, period):
        # Convert to numpy array if it's a Series or list
        if isinstance(prices, pd.Series):
            index = prices.index
            prices = prices.values
        else:
            index = range(len(prices))

        if len(prices) < period:
            raise ValueError("Not enough data to compute SMMA")

        smma = [sum(prices[:period]) / period]  # initial SMA

        for i in range(period, len(prices)):
            prev_smma = smma[-1]
            new_smma = (prev_smma * (period - 1) + prices[i]) / period
            smma.append(new_smma)

        # Final index must match length of smma
        smma_index = index[period - 1:]  # aligned with smma list
        return pd.Series(smma, index=smma_index)
    
    def test_trade(self, currentvalue, tradeDirection):
        if self.active_order > 0:
            return None
        if tradeDirection == self.buy_enum:
            print("🔼 BUY signal!")
            # print(currentvalue)
            resp = self.place_order('buy', 10000, currentvalue)  # Buy 1000 units
            self.insert_order(int(resp['lastTransactionID']),self.instrument,10000, currentvalue, self.buy_enum, 1)
            print(resp)
            self.active_order = int(resp['lastTransactionID']) if (int(resp['lastTransactionID']) > 0) else 0
            print('lasttransactionid')
            print(self.active_order)
            # self.buy_current_status = currentvalue
        elif tradeDirection == self.sell_enum:
            print("🔽 SELL signal!")
            # print(currentvalue)
            resp = self.place_order('sell', 10000, currentvalue)  # Buy 1000 units
            self.insert_order(int(resp['lastTransactionID']),self.instrument,10000, currentvalue, self.buy_enum, 1)
            print(resp)
            self.active_order = int(resp['lastTransactionID']) if (int(resp['lastTransactionID']) > 0) else 0
            print('lasttransactionid')
            print(self.active_order)
            # self.sell_current_status = currentvalue
    
    def trim_to_6_decimal_places(self, value):
        decimal_value = Decimal(value)  # value is a string here
        return float(decimal_value.quantize(Decimal("0.00001"), rounding=ROUND_DOWN))
    
    def calculateTakeProfit(self, direction, pips, entry_price):
        pip_value = self.pip_value  # For most USD majors like EUR/USD; change to 0.01 for JPY pairs

        if direction.lower() == 'buy':
            return self.trim_to_6_decimal_places(entry_price + (pips * pip_value))
        elif direction.lower() == 'sell':
            return self.trim_to_6_decimal_places(entry_price - (pips * pip_value))
        else:
            raise ValueError("Direction must be 'buy' or 'sell'")
        
    def calculateStopLoss(self, direction, pips, entry_price):
        pip_value = self.pip_value  # For most USD majors like EUR/USD; change to 0.01 for JPY pairs

        if direction.lower() == 'buy':
            return self.trim_to_6_decimal_places(entry_price - (pips * pip_value))
        elif direction.lower() == 'sell':
            return self.trim_to_6_decimal_places(entry_price + (pips * pip_value))
        else:
            raise ValueError("Direction must be 'buy' or 'sell'")
         
        
    def exitTrade(self, currentvalue, difference):
        if (difference > 0 and difference >= 1) or (difference < 0 and abs(difference) >= 3) and self.buy_current_status > 0:
                self.buy_current_status = 0
                self.total_pip_profit += difference
        elif (difference > 0 and difference >= 1) or (difference < 0 and abs(difference) >= 3) and self.sell_current_status > 0:
                self.sell_current_status = 0
                self.total_pip_profit += difference
        else:
                return


    def calculate_williams_fractals(df):
        df['fractal_top'] = (
            (df['high'].shift(2) < df['high'].shift(0)) &
            (df['high'].shift(1) < df['high'].shift(0)) &
            (df['high'].shift(-1) < df['high'].shift(0)) &
            (df['high'].shift(-2) < df['high'].shift(0))
        )

        df['fractal_bottom'] = (
            (df['low'].shift(2) > df['low'].shift(0)) &
            (df['low'].shift(1) > df['low'].shift(0)) &
            (df['low'].shift(-1) > df['low'].shift(0)) &
            (df['low'].shift(-2) > df['low'].shift(0))
        )

        return df
    
    def calculate_average_slope(self, smma_values, pip_value=0.0001, N=3, M=5):
        """
        Calculate the average slope (in pips) of the SMMA over M segments, each using N candles.
        
        Args:
            smma_values (list or pd.Series): List or Series of SMMA values.
            pip_value (float): The pip value to convert raw slope into pips.
            N (int): Number of candles per slope segment.
            M (int): Number of slope segments to average.

        Returns:
            float: Average slope in pips.
        """
        slopes = []
        for i in range(len(smma_values) - M, len(smma_values)):
            if i - N < 0:
                continue
            raw_slope = (smma_values[i] - smma_values[i - N]) / N
            slope_in_pips = raw_slope / pip_value
            slopes.append(slope_in_pips)

        avg_slope = sum(slopes) / len(slopes) if slopes else 0
        return avg_slope

    def confirm_volume(self, df, volume_multiplier=1, lookback=10):
        recent_volume = df['volume'].iloc[-1]
        avg_volume = df['volume'].iloc[-lookback:].mean()
        # print ("recent_volume", recent_volume)
        # print ("avg_volume", avg_volume)
        # print ("avg_volume * volume_multiplier", avg_volume * volume_multiplier)
        return recent_volume > avg_volume * volume_multiplier
    
    def calculate_stochastic_oscillator(self, data, k_period=14, k_smooth=3, d_period=3):
        """
        Calculates the Stochastic Oscillator (%K and %D) for a given OHLC DataFrame.

        Args:
            data (pd.DataFrame): DataFrame with columns ['high', 'low', 'close'].
            k_period (int): Lookback period for %K line.
            k_smooth (int): Smoothing for %K line.
            d_period (int): Smoothing period for %D line (moving average of %K).

        Returns:
            pd.DataFrame: Original DataFrame with added '%K' and '%D' columns.
        """
        high_roll = data['high'].rolling(window=k_period)
        low_roll = data['low'].rolling(window=k_period)

        lowest_low = low_roll.min()
        highest_high = high_roll.max()

        # Raw %K value
        percent_k_raw = 100 * (data['close'] - lowest_low) / (highest_high - lowest_low)

        # Smoothed %K
        percent_k = percent_k_raw.rolling(window=k_smooth).mean()

        # %D as a moving average of %K
        percent_d = percent_k.rolling(window=d_period).mean()

        # Add to DataFrame
        data['%K'] = percent_k
        data['%D'] = percent_d

        return data
    
    import pandas as pd


    def volume_oscillator(df, short_len=5, long_len=10, method='ema'):
        """
        Calculate the Volume Oscillator, similar to Pine Script for TradingView.
        
        Parameters:
        - df (pd.DataFrame): Must include a 'volume' column (tick volume).
        - short_len (int): Period for the short moving average.
        - long_len (int): Period for the long moving average.
        - method (str): 'ema' or 'sma' for exponential or simple moving average.
        
        Returns:
        - pd.Series: Volume oscillator values (%).
        """

        if 'volume' not in df.columns:
            raise ValueError("DataFrame must contain a 'volume' column.")

        if method == 'ema':
            short_ma = df['volume'].ewm(span=short_len, adjust=False).mean()
            long_ma = df['volume'].ewm(span=long_len, adjust=False).mean()
        elif method == 'sma':
            short_ma = df['volume'].rolling(window=short_len).mean()
            long_ma = df['volume'].rolling(window=long_len).mean()
        else:
            raise ValueError("Method must be 'ema' or 'sma'.")

        vol_osc = 100 * (short_ma - long_ma) / long_ma
        return vol_osc

    def calculate_macd(self, data, fast_period=12, slow_period=26, signal_period=9):
        """
        Calculates the MACD, Signal line, and MACD Histogram.

        Args:
            data (pd.DataFrame): DataFrame with a 'close' column.
            fast_period (int): Period for the fast EMA.
            slow_period (int): Period for the slow EMA.
            signal_period (int): Period for the signal line EMA.

        Returns:
            pd.DataFrame: Original DataFrame with added 'MACD', 'Signal', and 'MACD_Hist' columns.
        """
        # Calculate the fast and slow EMAs
        ema_fast = data['close'].ewm(span=fast_period, adjust=False).mean()
        ema_slow = data['close'].ewm(span=slow_period, adjust=False).mean()

        # Calculate MACD line
        macd_line = ema_fast - ema_slow

        # Calculate Signal line
        signal_line = macd_line.ewm(span=signal_period, adjust=False).mean()

        # MACD Histogram
        macd_hist = macd_line - signal_line

        # Add to DataFrame
        data['MACD'] = macd_line
        data['Signal'] = signal_line
        data['MACD_Hist'] = macd_hist

        return data
    
    def calculate_ema(self, data, price_column='close', window=10):
    # 
    # Calculate the Exponential Moving Average (EMA) for a given price series.

    # Parameters:
    # - data (pd.DataFrame): DataFrame with price data (must include 'close' or specified column).
    # - period (int): Number of periods for the EMA (default is 20).
    # - price_column (str): Column name to use for price (default is 'close').

    # Returns:
    # - pd.Series: EMA values.
    # 
        if price_column not in data.columns:
            raise ValueError(f"Column '{price_column}' not found in data.")
        
        return data[price_column].ewm(span=window, adjust=False).mean()

    # Define the trading strategy using SMA and Bollinger Bands
    def trading_strategy(self,granularity):
        # dayData = self.get_historical_data(self.instrument, count=2, granularity='D')
        # yesterday_high = dayData['high'].iloc[-1]
        # yesterday_low = dayData['low'].iloc[-1]
        # print(dayData)
        # print(dayData['high'].iloc[-1])
        # sys.exit()

        data = self.get_historical_data(self.instrument, count=200, granularity=granularity)

        # print(data.tail(50))
        # sys.exit()
        ema_short = self.calculate_ema(data, 'close', 15)
        ema_medium = self.calculate_ema(data, 'close', 25)
        ema_long = self.calculate_ema(data, 'close', 35)

        ema_rsi = self.calculate_rsi(data)

        data_close = data['close']

        smma21 = self.calculate_smma(data_close,21)
        smma50 = self.calculate_smma(data_close,50)
        smma200 = self.calculate_smma(data_close,200)

        # stochOsci = self.calculate_stochastic_oscillator(data, k_period=14, k_smooth=3, d_period=3 )
        # macd = self.calculate_macd(data)


        confirm_volume = self.confirm_volume(data)

        # print(stochOsci)
        # print(macd)

        # sys.exit()
        
        avg_slope_short_ema = self.calculate_average_slope(ema_short.tail(50).reset_index(drop=True), pip_value=self.pip_value, N=3, M=3)
        avg_slope_medium_ema = self.calculate_average_slope(ema_medium.tail(50).reset_index(drop=True), pip_value=self.pip_value, N=3, M=4)
        avg_slope_long_ema = self.calculate_average_slope(ema_long.tail(50).reset_index(drop=True), pip_value=self.pip_value, N=5, M=5)

        # print(type(smma21))
        # sys.exit()

        current_price = data['close'].iloc[-1]

        # pip_difference_up = (yesterday_high - current_price) / self.pip_value
        # pip_difference_down = (current_price - yesterday_low) / self.pip_value

        rsi = ema_rsi.iloc[-1]

        volatility_scale_pips = abs(ema_short.iloc[-1] - ema_medium.iloc[-1]) / self.pip_value
        print(f"Instrument: {self.instrument} | ema_short: {ema_short.iloc[-1]} | ema_medium: {ema_medium.iloc[-1]} | ema_long: {ema_long.iloc[-1]} | volatility_scale_pips: {volatility_scale_pips} |"
      f"avg_slope_short_ema: {avg_slope_short_ema} | avg_slope_medium_ema: {avg_slope_medium_ema} | avg_slope_long_ema: {avg_slope_long_ema} | RSI: {rsi} | confirm_volume: {confirm_volume} | current_price: {current_price} |"
      f"current_price: {current_price}")
        
        # print('avg_slope21 =>', avg_slope21)
        # print('avg_slope50 =>', avg_slope50)
        # print('avg_slope200=>', avg_slope200)

        # print('smma21 =>', smma21.iloc[-1])
        # print('smma50 =>', smma50.iloc[-1])
        # print('smma200=>', smma200.iloc[-1])

        # print('current_price =>', current_price)

        # plt.plot(smma21)
        # plt.title("SMMA 21")
        # plt.show()
        # prediction = self.model.predict(input_data)[0]
        # print("🤖 ML Prediction:", "UP" if prediction == 1 else "DOWN")
        
        # return
        # self.calculate_trade(current_price)

        # resp = self.place_order('buy', 1000, current_price)  # Buy 1000 units
        # print(resp)

        # sys.exit()
        
        # Check buy/sell conditions

        # Recommended Slope Thresholds (in pips)
        # These values assume you're working on a forex pair like EUR/USD and using a pip value of 0.0001 (as your function does):

        # SMMA	Strong Uptrend	Strong Downtrend
        # SMMA 21	> +0.8 to +1.5 pips	< –0.8 to –1.5 pips
        # SMMA 50	> +0.5 to +1.0 pips	< –0.5 to –1.0 pips
        # SMMA 200	> +0.3 to +0.6 pips	< –0.3 to –0.6 pips

        # detect_bullish_patterns = self.detect_bullish_patterns(data.tail(5).reset_index(drop=True))
        # detect_bearish_patterns = self.detect_bearish_patterns(data.tail(5).reset_index(drop=True))

        # print('detect_bullish_patterns =>',detect_bullish_patterns)
        # print('detect_bearish_patterns =>',detect_bearish_patterns)

        # price_movement = connection.currency_pair_first_hour_breakout[self.instrument]

        

        if ((ema_short.iloc[-1] > ema_medium.iloc[-1] > ema_long.iloc[-1]) and volatility_scale_pips >= 4):
            detect_bullish_patterns = self.detect_bullish_patterns(data.tail(5).reset_index(drop=True))
            if(detect_bullish_patterns):
                # print(detect_bullish_patterns)
                self.test_trade(current_price,self.buy_enum)

        elif ((ema_short.iloc[-1] < ema_medium.iloc[-1] < ema_long.iloc[-1]) and volatility_scale_pips >= 4):
            detect_bearish_patterns = self.detect_bearish_patterns(data.tail(5).reset_index(drop=True))
            if(detect_bearish_patterns):
                # print(detect_bearish_patterns)
                self.test_trade(current_price,self.sell_enum)


    def checkOrderActive(self):
        orders = rocketobj.get_active_orders()
        if(len(orders) > 0):
            client = oandapyV20.API(access_token=self.access_token)
            request = OrderDetails(accountID=self.account_id, orderID=orders[0][1])
            client.request(request)
            orderstatus = request.response
            # print(orderstatus['order']['state'])
            # sys.exit()
            if(orderstatus['order']['state'] != 'PENDING'):
                self.active_order = 0
                self.update_order(orders[0][0], orders[0][1], 2)
                return False
            return True
        else:
            return False
        

    def detect_bullish_patterns(self, df):
        patterns = []

        if len(df) < 4:
            return patterns  # Not enough candles

        # Determine if last candle is complete
        if df.iloc[-1]['complete']:
            # Use last 3 candles (all complete)
            c1 = df.iloc[-3]
            c2 = df.iloc[-2]
            c3 = df.iloc[-1]
        else:
            # Skip the incomplete last candle
            if len(df) < 5:
                return patterns  # Not enough completed candles
            c1 = df.iloc[-4]
            c2 = df.iloc[-3]
            c3 = df.iloc[-2]

        if(c3['volume'] < c2['volume']):
            return patterns

        # Bullish Engulfing
        if (c2['close'] < c2['open'] and  # previous bearish
            c3['close'] > c3['open'] and  # current bullish
            c3['close'] > c2['open'] and
            c3['open'] < c2['close']):
            patterns.append("Bullish Engulfing")

        # Hammer
        body = abs(c3['close'] - c3['open'])
        lower_shadow = min(c3['open'], c3['close']) - c3['low']
        upper_shadow = c3['high'] - max(c3['open'], c3['close'])

        if (lower_shadow > 2 * body and upper_shadow < body and c3['close'] > c3['open']):
            patterns.append("Hammer")

        # Morning Star
        if (c1['close'] < c1['open'] and
            abs(c2['close'] - c2['open']) < abs(c1['open'] - c1['close']) * 0.5 and
            c3['close'] > c3['open'] and
            c3['close'] > (c1['open'] + c1['close']) / 2):
            patterns.append("Morning Star")

        # Piercing Line
        # midpoint = (c2['open'] + c2['close']) / 2
        # if (c2['close'] < c2['open'] and
        #     c3['open'] < c2['close'] and
        #     c3['close'] > midpoint and
        #     c3['close'] < c2['open']):
        #     patterns.append("Piercing Line")

        return patterns
    

    def detect_bearish_patterns(self, df):
        patterns = []

        if len(df) < 4:
            return patterns  # Not enough candles

        # Determine if last candle is complete
        if df.iloc[-1]['complete']:
            # Use last 3 candles (all complete)
            c1 = df.iloc[-3]
            c2 = df.iloc[-2]
            c3 = df.iloc[-1]
        else:
            # Skip the incomplete last candle
            if len(df) < 5:
                return patterns  # Not enough completed candles
            c1 = df.iloc[-4]
            c2 = df.iloc[-3]
            c3 = df.iloc[-2]

        if(c3['volume'] < c2['volume']):
            return patterns

        # Bearish Engulfing
        if (c2['close'] > c2['open'] and  # previous bullish
            c3['close'] < c3['open'] and  # current bearish
            c3['open'] > c2['close'] and
            c3['close'] < c2['open']):
            patterns.append("Bearish Engulfing")

        # Shooting Star
        body = abs(c3['close'] - c3['open'])
        upper_shadow = c3['high'] - max(c3['open'], c3['close'])
        lower_shadow = min(c3['open'], c3['close']) - c3['low']

        if (upper_shadow > 2 * body and lower_shadow < body and c3['close'] < c3['open']):
            patterns.append("Shooting Star")

        # Evening Star
        if (c1['close'] > c1['open'] and
            abs(c2['close'] - c2['open']) < abs(c1['close'] - c1['open']) * 0.5 and
            c3['close'] < c3['open'] and
            c3['close'] < (c1['open'] + c1['close']) / 2):
            patterns.append("Evening Star")

        # Dark Cloud Cover
        # midpoint = (c2['open'] + c2['close']) / 2
        # if (c2['close'] > c2['open'] and
        #     c3['open'] > c2['close'] and
        #     c3['close'] < midpoint and
        #     c3['close'] > c2['open']):
        #     patterns.append("Dark Cloud Cover")

        return patterns

        
        

    # Main function to run the bot
    def run_bot(self,granularity):
        # while True:
        currency_array = list(connection.currency_pair_array)
        for i in range(0, len(currency_array)):
            if(self.active_order > 0):
                break
            self.instrument = currency_array[i]
            self.pip_value = connection.pip_values[currency_array[i]]
            self.trading_strategy(granularity)

    def insert_order(self, order_id, instrument, units, price, side, status):
        conn = self.connect_db()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO orders (order_id, instrument, units, price, side, status)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (order_id, instrument, units, price, side, status))
        conn.commit()
        cursor.close()
        conn.close()

    def update_order(self, id, order_id, status, price=None):
        conn = self.connect_db()
        cursor = conn.cursor()
        if price is not None:
            cursor.execute('''
                UPDATE orders
                SET status = ?, price = ?
                WHERE order_id = ? AND id = ?
            ''', (status, price, order_id, id))
        else:
            cursor.execute('''
                UPDATE orders
                SET status = ?
                WHERE order_id = ? AND id = ?
            ''', (status, order_id, id))
        conn.commit()
        conn.close()

    def connect_db(self):
        return sqlite3.connect('rockpaper.db')
        


# def create_orders_table():
#         conn = connect_db()
#         cursor = conn.cursor()
#         # cursor.execute('''
#         #     DROP TABLE orders
#         # ''')
#         cursor.execute('''
#             CREATE TABLE IF NOT EXISTS orders (
#                 id INTEGER PRIMARY KEY AUTOINCREMENT,
#                 order_id INTEGER (20) NOT NULL,
#                 instrument VARCHAR(11) NOT NULL,
#                 units INTEGER NOT NULL,
#                 price REAL,
#                 side TINY INTEGER (1),
#                 status TINY INTEGER (1),
#                 timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
#             );
#         ''')
#         conn.commit()
#         cursor.close()
#         conn.close()    

# create_orders_table()

    def get_active_orders(self):
        conn = self.connect_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM orders WHERE status = 1")
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return rows
    
    def truncate_orders(self):
        conn = self.connect_db()
        cursor = conn.cursor()
        cursor.execute('''
            DELETE FROM orders
        ''')
        conn.commit()
        cursor.close()
        conn.close()


rocketobj = RayOfLight()

# rocketobj.insert_order(432423,'EUR_USD',10000, 321321, 1, 1)
# orders = rocketobj.truncate_orders()
# print(orders)
# if(len(orders) > 0):
#     rocketobj.update_order(orders[0][0], orders[0][1], 2)
# sys.exit()
# rocketobj.run_bot()
# time.sleep(5)  # Run the strategy every 60 seconds
    # if __name__ == "__main__":
i = 0
while True:
    # print(rocketobj.trim_to_6_decimal_places(3.33422343246547654))
    # sys.exit()
    time.sleep(1)
    print(i)
    # if(i==0):
    #     rocketobj.active_order = 236
    i += 1
    if(rocketobj.checkOrderActive() != True):
        rocketobj.run_bot('M30')
        # rocketobj.run_bot('M45')
        rocketobj.run_bot('H1')
    
