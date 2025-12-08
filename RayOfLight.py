import oandapyV20 
import oandapyV20.endpoints as endpoints
import oandapyV20.endpoints.instruments as instruments
from oandapyV20.endpoints.instruments import InstrumentsCandles
from oandapyV20.endpoints.orders import OrderCreate
from oandapyV20.endpoints.orders import OrderDetails
from oandapyV20.endpoints.trades import TradeCRCDO
from oandapyV20.endpoints.orders import OrderReplace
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
import ta # technical analysis library


class RayOfLight:
    """Order and trade status enums"""
    order_status_default = 0
    order_status_pending = 1
    order_status_complete = 2
    order_status_deleted = 3

    """Trade direction enums"""
    buy_enum = 1
    sell_enum = 2

    active_order = 0

    """TP/SL Parameters"""
    tpslratio = 1
    takeProfitPips = 3
    stopLossPips = takeProfitPips * tpslratio

    trends = {0: 'uptrend', 1: 'downtrend', 2: 'sideways', 4: 'strong_uptrend', 5: 'strong_downtrend'}
    higher_timeframe_trend = 1

    def __init__(self):
        """
        Initialize the RayOfLight trading bot with OANDA credentials and feature list.
        """
        self.account_id = connection.oanda_account_id_global
        self.access_token = connection.oanda_access_token_global
        self.client = oandapyV20.API(access_token=self.access_token)
        self.features = ['rsi', 'ema_10', 'ema_30', 'bb_upper', 'bb_lower', 'candle_size', 'price_vs_ema', 'momentum']

    # Function to get historical data for the currency pair
    def get_historical_data(self, instrument, count=50, granularity='M5'):
        """
        Fetch historical candle data for a given instrument and granularity.
        Args:
            instrument (str): Currency pair symbol.
            count (int): Number of candles to fetch.
            granularity (str): Timeframe for candles (e.g., 'M5', 'S5').
        Returns:
            pd.DataFrame: DataFrame with columns time, volume, close, high, low, open, complete.
        """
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
    def place_order(self, order_type, units, instrument, pip_value):
        """
        Place a buy or sell order with calculated take profit and stop loss.
        Args:
            order_type (str): 'buy' or 'sell'.
            units (int): Number of units to trade.
            instrument (str): Currency pair symbol.
            pip_value (float): Value of one pip for the instrument.
        Returns:
            dict: API response from OANDA.
        """
        data = self.get_historical_data(instrument, count=1, granularity='S5')
        currentprice = data['close'].iloc[-1]
        takeprofit = str(self.trim_to_6_decimal_places(abs(self.takeProfitPips * pip_value)))
        stoploss = str(self.trim_to_6_decimal_places(abs(self.stopLossPips * pip_value)))
        # stoploss = self.calculateStopLoss(order_type, self.stopLossPips, currentprice, pip_value)
        print(takeprofit)
        print(stoploss)
        # print(currentprice)
        # print(currentprice)
        # sys.exit()
        client = oandapyV20.API(access_token=self.access_token)
        data = {
            "order": {
                "units": units,
                "instrument": instrument,
                "timeInForce": "FOK",
                "type": "MARKET",
                "positionFill": "DEFAULT",
                "stopLossOnFill": {
                    "distance": stoploss  # Stop Loss below market price
                },
                "takeProfitOnFill": {
                    "distance": takeprofit  # Take Profit above market price
                },
                # "guaranteedStopLossOnFill": {
                #     "price": str(stoploss)  # Guaranteed Stop Loss slightly beyond regular SL
                # },
                # "trailingStopLossOnFill": {
                #     "distance": str(self.trim_to_6_decimal_places(abs(self.stopLossPips * pip_value)))
                # },
            }
        }
        # print(data)
        if order_type.lower() == 'buy':
            data["order"]["units"] = abs(units)
        elif order_type.lower() == 'sell':
            data["order"]["units"] = -abs(units)

        # response = self.client.request(endpoints.orders.OrderCreate(accountID=self.account_id, data=data))
        response = OrderCreate(accountID=self.account_id, data=data)
        print("response", response) 
        return client.request(response)
        # return response
    
    def calculate_rsi(self, data, period=14):
        """
        Calculate the Relative Strength Index (RSI) for a price series.
        Args:
            data (pd.DataFrame): DataFrame with a 'close' column.
            period (int): RSI period.
        Returns:
            pd.Series: RSI values.
        """
        delta = data['close'].diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)

        avg_gain = gain.rolling(window=period).mean()
        avg_loss = loss.rolling(window=period).mean()

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))

        return rsi
    
    def calculate_smma(self, prices, period):
        """
        Calculate the Smoothed Moving Average (SMMA) for a price series.
        Args:
            prices (pd.Series or list): Price data.
            period (int): SMMA period.
        Returns:
            pd.Series: SMMA values.
        """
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
    
    def launch_trade(self, currentvalue, tradeDirection, instrument, pip_value):
        if self.active_order > 0:
            return None
        if tradeDirection == self.buy_enum:
            print("🔼 BUY signal!")
            # print(currentvalue)
            resp = self.place_order('buy', 10000, instrument, pip_value)  # Buy 10000 units
            print("resp", resp)
            if(resp['lastTransactionID']):
                self.insert_order(
                    int(resp['lastTransactionID']),
                    instrument,
                    resp['orderCreateTransaction']['units'], 
                    resp['orderFillTransaction']['price'], 
                    self.buy_enum, 
                    resp['orderCreateTransaction']['takeProfitOnFill']['distance'], 
                    resp['orderCreateTransaction']['stopLossOnFill']['distance'], 
                    self.order_status_pending,
                    resp['orderFillTransaction']['id']
                )
            self.active_order = int(resp['lastTransactionID']) if (int(resp['lastTransactionID']) > 0) else 0
        elif tradeDirection == self.sell_enum:
            print("🔽 SELL signal!")
            # print(currentvalue)
            resp = self.place_order('sell', 10000, instrument, pip_value)  # Buy 1000 units
            self.insert_order(
                int(resp['lastTransactionID']), 
                instrument, 
                resp['orderCreateTransaction']['units'], 
                resp['orderFillTransaction']['price'], 
                self.sell_enum, 
                resp['orderCreateTransaction']['takeProfitOnFill']['distance'], 
                resp['orderCreateTransaction']['stopLossOnFill']['distance'], 
                self.order_status_pending, 
                resp['orderFillTransaction']['id'])
            self.active_order = int(resp['lastTransactionID']) if (int(resp['lastTransactionID']) > 0) else 0
    
    def trim_to_6_decimal_places(self, value):
        decimal_value = Decimal(value)
        return float(decimal_value.quantize(Decimal("0.00001"), rounding=ROUND_DOWN))
    
    def calculateTakeProfit(self, direction, pips, entry_price, pip_value):
        # pip_value = self.pip_value  # For most USD majors like EUR/USD; change to 0.01 for JPY pairs

        if direction.lower() == 'buy':
            return self.trim_to_6_decimal_places(entry_price + (pips * pip_value))
        elif direction.lower() == 'sell':
            return self.trim_to_6_decimal_places(entry_price - (pips * pip_value))
        else:
            raise ValueError("Direction must be 'buy' or 'sell'")
    
    def calculateStopLoss(self, direction, pips, entry_price, pip_value):
        # pip_value = self.pip_value  # For most USD majors like EUR/USD; change to 0.01 for JPY pairs

        if direction.lower() == 'buy':
            return self.trim_to_6_decimal_places(entry_price - (pips * pip_value))
        elif direction.lower() == 'sell':
            return self.trim_to_6_decimal_places(entry_price + (pips * pip_value))
        else:
            raise ValueError("Direction must be 'buy' or 'sell'")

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
    def trading_strategy(self,granularity, instrument, pip_value):
        dataM15 = self.get_historical_data(instrument, count=200, granularity='M15')
        dataM30 = self.get_historical_data(instrument, count=200, granularity='M30')
        dataM1 = self.get_historical_data(instrument, count=200, granularity='M1')

        ema_shortM30 = self.calculate_ema(dataM30, 'close', 15)
        ema_mediumM30 = self.calculate_ema(dataM30, 'close', 25)
        ema_longM30 = self.calculate_ema(dataM30, 'close', 35)

        ema_shortM15 = self.calculate_ema(dataM15, 'close', 15)
        ema_mediumM15 = self.calculate_ema(dataM15, 'close', 25)
        ema_longM15 = self.calculate_ema(dataM15, 'close', 35)

        ema_M1 = self.calculate_ema(dataM1, 'close', 20)

        ema_rsi = self.calculate_rsi(dataM1)

        # data_close = data15['close']

        # smma21 = self.calculate_smma(data_close,21)
        # smma50 = self.calculate_smma(data_close,50)
        # smma200 = self.calculate_smma(data_close,200)



        confirm_volume = self.confirm_volume(dataM15)
        
        avg_slope_short_ema = self.calculate_average_slope(ema_shortM30.tail(50).reset_index(drop=True), pip_value=pip_value, N=3, M=3)
        avg_slope_medium_ema = self.calculate_average_slope(ema_mediumM30.tail(50).reset_index(drop=True), pip_value=pip_value, N=3, M=4)
        avg_slope_long_ema = self.calculate_average_slope(ema_longM30.tail(50).reset_index(drop=True), pip_value=pip_value, N=5, M=5)

        current_price = dataM1['close'].iloc[-1]
        # print("current_price", current_price)
        # sys.exit()
        # self.launch_trade(current_price, self.buy_enum, instrument, pip_value)
        # sys.exit()
        
        rsi = ema_rsi.iloc[-1]

        # dataForVolatilityCheck = self.get_historical_data(instrument, count=14, granularity='M15')
        atr = ta.volatility.AverageTrueRange(high=dataM1['high'], low=dataM1['low'], close=dataM1['close'], window=6)
        dataM1['atr'] = atr.average_true_range()
        # Define your own threshold
        print(dataM1['atr'].iloc[-1] > (pip_value * connection.atrRanges[instrument]['M1']))
        print(dataM1['atr'].iloc[-1])
        print(pip_value)
        print(connection.atrRanges[instrument]['M1'])
        print(pip_value * connection.atrRanges[instrument]['M5'])
        is_active = dataM1['atr'].iloc[-1] > (pip_value * connection.atrRanges[instrument]['M1'])  # e.g., >8 pips on EURUSD
        # print('is_active', is_active)
        # sys.exit()
        volatility_scale_pips = abs(ema_shortM30.iloc[-1] - ema_mediumM30.iloc[-1]) / pip_value
        print(f"Instrument: {instrument} | ema_shortM30: {ema_shortM30.iloc[-1]} | ema_mediumM30: {ema_mediumM30.iloc[-1]} | ema_longM30: {ema_longM30.iloc[-1]} | volatility_scale_pips: {volatility_scale_pips} |"
      f"avg_slope_short_ema: {avg_slope_short_ema} | avg_slope_medium_ema: {avg_slope_medium_ema} | avg_slope_long_ema: {avg_slope_long_ema} | RSI: {rsi} | confirm_volume: {confirm_volume} | current_price: {current_price} |"
      f"current_price: {current_price} | current_hour : {dataM1['time'].iloc[-1]} | dataM1: {dataM1['atr'].iloc[-1]} | is_active: {is_active} ")        

        # Use 1-minute pullback detectors before launching a trade
        if ((ema_shortM30.iloc[0] > ema_mediumM30.iloc[0] > ema_longM30.iloc[0]) and (ema_shortM15.iloc[0] > ema_mediumM15.iloc[0] > ema_longM15.iloc[0]) and is_active):
            if (dataM1['close'].iloc[-1] < ema_M1.iloc[-1] and ema_rsi.iloc[-1] < 40) or (dataM1['close'].iloc[-2] < ema_M1.iloc[-2] and ema_rsi.iloc[-2] < 40):
                if dataM1['close'].iloc[0] > ema_M1.iloc[0] and ema_rsi.iloc[0] > 50:
                    self.launch_trade(current_price, self.buy_enum, instrument, pip_value)
            # pullback_buy = self.check_pullback_for_buy(dataM1)
            # detect_bullish_patterns = self.detect_bullish_patterns(dataM1.tail(5).reset_index(drop=True))
            # if pullback_buy.get('is_pullback') or detect_bullish_patterns:

        elif ((ema_shortM30.iloc[0] < ema_mediumM30.iloc[0] < ema_longM30.iloc[0]) and (ema_shortM15.iloc[0] < ema_mediumM15.iloc[0] < ema_longM15.iloc[0]) and is_active):
            if (dataM1['close'].iloc[-1] > ema_M1.iloc[-1] and ema_rsi.iloc[-1] > 60) or (dataM1['close'].iloc[-2] > ema_M1.iloc[-2] and ema_rsi.iloc[-2] > 60):
                if dataM1['close'].iloc[0] < ema_M1.iloc[0] and ema_rsi.iloc[0] < 50:
                    self.launch_trade(current_price, self.sell_enum, instrument, pip_value)
            # pullback_sell = self.check_pullback_for_sell(dataM1)
            # detect_bearish_patterns = self.detect_bearish_patterns(dataM1.tail(5).reset_index(drop=True))
            # if pullback_sell.get('is_pullback') or detect_bearish_patterns:

    def checkOrderActive(self):
        response = {'order': None, 'orderResponse': None}
        orders = rocketobj.get_active_orders()
        if(len(orders) > 0):
            client = oandapyV20.API(access_token=self.access_token)
            request = OrderDetails(accountID=self.account_id, orderID=orders[0][1])
            try:
                client.request(request)
            except Exception as e:
                print(f"API Error: {e}")
                # Optionally log to a file
            orderResponse = request.response
            # print   ("orderResponse", orderResponse)
            # sys.exit()
            # Defensive validation: ensure expected keys exist and are non-empty.
            if not isinstance(orderResponse, dict):
                raise RuntimeError(f"Unexpected orderResponse (not a dict): {orderResponse}")
            if 'order' not in orderResponse:
                raise RuntimeError(f"'order' missing in orderResponse: {orderResponse}")
            # check that state is present and non-empty
            if 'state' not in orderResponse['order'] or not orderResponse['order']['state']:
                raise RuntimeError(f"'order.state' missing or empty in orderResponse: {orderResponse}")

            if orderResponse['order']['state'] != 'PENDING':
                self.active_order = 0
                # attempt to grab lastTransactionID safely
                last_tx = orderResponse.get('lastTransactionID') if isinstance(orderResponse, dict) else None
                self.update_order_in_local_db(orders[0][0], orders[0][1], self.order_status_complete, None, None, None, last_tx)
                return response
            response['order'] = orders[0]
            response['orderResponse'] = orderResponse
            return response
        else:
            return response
    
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

    def check_pullback_for_buy(self, df, lookback_trend=30, pullback_window=5, max_retracement=0.5, min_retracement=0.02):
        """
        Detect a buy-entry pullback on a 1-minute dataframe `df`.

        Heuristic:
        - Assumes higher-timeframe trend has been confirmed externally.
        - Finds a recent up-leg in the `lookback_trend` window preceding the last `pullback_window` candles.
        - Measures retracement from that up-leg's top down to the lowest low in the pullback window.
        - Confirms a small retracement (between min_retracement and max_retracement) and presence
          of at least one bullish rejection candle in the pullback window.

        Returns a dict with diagnostic fields and 'is_pullback' boolean.
        """
        out = {'is_pullback': False, 'retracement': None, 'prev_low': None, 'prev_high': None, 'pullback_low': None, 'pullback_high': None, 'pullback_bullish_candles': 0}

        if not isinstance(df, pd.DataFrame) or len(df) < (lookback_trend + pullback_window + 1):
            return out

        # Use completed candles only: if last candle incomplete, drop it
        if not df.iloc[-1]['complete']:
            df = df.iloc[:-1]
            if len(df) < (lookback_trend + pullback_window + 1):
                return out

        trend_end_idx = len(df) - pullback_window
        trend_start_idx = max(0, trend_end_idx - lookback_trend)
        trend_slice = df.iloc[trend_start_idx:trend_end_idx]
        pullback_slice = df.iloc[-pullback_window:]

        # Determine the prior up-leg
        prev_low = float(trend_slice['low'].min())
        prev_high = float(trend_slice['high'].max())
        pullback_low = float(pullback_slice['low'].min())
        pullback_high = float(pullback_slice['high'].max())

        total_move = prev_high - prev_low
        if total_move <= 0:
            return out

        retracement = (prev_high - pullback_low) / total_move

        bullish_count = int((pullback_slice['close'] > pullback_slice['open']).sum())

        out.update({'retracement': float(retracement), 'prev_low': prev_low, 'prev_high': prev_high, 'pullback_low': pullback_low, 'pullback_high': pullback_high, 'pullback_bullish_candles': bullish_count})

        # Conditions: retracement in allowed band and at least one bullish candle in pullback slice
        if retracement >= min_retracement and retracement <= max_retracement and bullish_count >= 1:
            # additional filter: last candle should be bullish or show wick rejection
            last = pullback_slice.iloc[-1]
            body = abs(last['close'] - last['open'])
            upper_wick = last['high'] - max(last['open'], last['close'])
            lower_wick = min(last['open'], last['close']) - last['low']
            # Accept either a bullish close or a small upper wick with bullish body
            if last['close'] > last['open'] or (lower_wick > body * 0.5):
                out['is_pullback'] = True

        return out

    def check_pullback_for_sell(self, df, lookback_trend=30, pullback_window=5, max_retracement=0.5, min_retracement=0.02):
        """
        Detect a sell-entry pullback on a 1-minute dataframe `df`.

        Heuristic mirrors `check_pullback_for_buy` but for down moves.
        Returns a dict with diagnostic fields and 'is_pullback' boolean.
        """
        out = {'is_pullback': False, 'retracement': None, 'prev_low': None, 'prev_high': None, 'pullback_low': None, 'pullback_high': None, 'pullback_bearish_candles': 0}

        if not isinstance(df, pd.DataFrame) or len(df) < (lookback_trend + pullback_window + 1):
            return out

        if not df.iloc[-1]['complete']:
            df = df.iloc[:-1]
            if len(df) < (lookback_trend + pullback_window + 1):
                return out

        trend_end_idx = len(df) - pullback_window
        trend_start_idx = max(0, trend_end_idx - lookback_trend)
        trend_slice = df.iloc[trend_start_idx:trend_end_idx]
        pullback_slice = df.iloc[-pullback_window:]

        # Determine the prior down-leg
        prev_low = float(trend_slice['low'].min())
        prev_high = float(trend_slice['high'].max())
        pullback_low = float(pullback_slice['low'].min())
        pullback_high = float(pullback_slice['high'].max())

        total_move = prev_high - prev_low
        if total_move <= 0:
            return out

        # retracement measured as upward move from prev_low towards prev_high
        retracement = (pullback_high - prev_low) / total_move

        bearish_count = int((pullback_slice['close'] < pullback_slice['open']).sum())

        out.update({'retracement': float(retracement), 'prev_low': prev_low, 'prev_high': prev_high, 'pullback_low': pullback_low, 'pullback_high': pullback_high, 'pullback_bearish_candles': bearish_count})

        # Conditions: retracement in allowed band and at least one bearish candle in pullback slice
        if retracement >= min_retracement and retracement <= max_retracement and bearish_count >= 1:
            last = pullback_slice.iloc[-1]
            body = abs(last['close'] - last['open'])
            upper_wick = last['high'] - max(last['open'], last['close'])
            lower_wick = min(last['open'], last['close']) - last['low']
            # Accept either a bearish close or a small lower wick with bearish body
            if last['close'] < last['open'] or (upper_wick > body * 0.5):
                out['is_pullback'] = True

        return out
    
    # Main function to run the bot
    def run_bot(self,granularity):
        # while True:
        currency_array = list(connection.currency_pair_array)
        for i in range(0, len(currency_array)):
            if(self.active_order > 0):
                break
            instrument = currency_array[i]
            pipvalue = connection.pip_values[currency_array[i]]
            # self.instrument = instrument
            # self.pip_value = pipvalue
            # print('self.pip_value =>', self.instrument)
            # return
            self.trading_strategy(granularity, instrument, pipvalue)

    def insert_order(self, trade_order_id, instrument, units, price, direction, take_profit, stop_loss, status, fill_transaction_id=None):
        conn = self.connect_db()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO orders (last_transaction_id, instrument, units, price, direction, take_profit, stop_loss, status, fill_transaction_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (trade_order_id, instrument, units, price, direction, take_profit, stop_loss, status, fill_transaction_id))
        conn.commit()
        cursor.close()
        conn.close()

    def update_order_in_local_db(self, id, trade_order_id, status, price=None, new_sl=None, new_tp = None, last_transaction_id=None):
        conn = self.connect_db()
        cursor = conn.cursor()
        if new_tp is not None:
            cursor.execute('''
                UPDATE orders
                SET status = ?, take_profit = ?, price = ?
                WHERE last_transaction_id = ? AND id = ?
            ''', (status, new_tp, price, trade_order_id, id))
        elif new_sl is not None:
            cursor.execute('''
                UPDATE orders
                SET status = ?, stop_loss = ?, price = ?
                WHERE last_transaction_id = ? AND id = ?
            ''', (status, new_sl, price, trade_order_id, id))
        elif price is not None:
            cursor.execute('''
                UPDATE orders
                SET status = ?, price = ?
                WHERE last_transaction_id = ? AND id = ?
            ''', (status, price, trade_order_id, id))
        else:
            cursor.execute('''
                UPDATE orders
                SET status = ?
                WHERE last_transaction_id = ? AND id = ?
            ''', (status, trade_order_id, id))
        conn.commit()
        conn.close()

    def connect_db(self):
        return sqlite3.connect('/home/jagraj/Projects/Robo/rockpaper.db')
    
    def get_active_orders(self):
        conn = self.connect_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM orders WHERE status = 1")
        rows = cursor.fetchall()
        # print(rows)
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
    
    def updateOrder(self, order, new_stop_loss_price=None, new_take_profit_price=None, new_price=None):
        
        """
        request = OrderDetails(accountID=self.account_id, orderID=order[1])
        try:
            client.request(request)
        except Exception as e:
            print(f"API Error: {e}")
            # Optionally log to a file
        orderstatus = request.response
        sys.exit()
        """
        if(new_take_profit_price is not None):
            data = {
                "takeProfit": {
                    "timeInForce": "GTC",
                    "price": str(new_take_profit_price)
                }
            }
        else:
            data = {
                "stopLoss": {
                    "timeInForce": "GTC",
                    "price": str(new_stop_loss_price)
                }
            }
        client = oandapyV20.API(access_token=self.access_token)
        response = TradeCRCDO(accountID=self.account_id, tradeID=order[10], data=data)
        try:
            response = client.request(response)
            print("Update Order Response:", response)
        except Exception as e:
            print(f"API Error: {e}")
            # Optionally log to a file
            #
        self.update_order_in_local_db(order[0], order[1], self.order_status_pending, new_price, new_stop_loss_price, new_take_profit_price, response['lastTransactionID'])
        return response

    def monitor(self, order, orderResponse):
        """
        Monitors an active order and moves stop loss closer to take profit when gain > 66%.
        """
        dataM1 = self.get_historical_data(order[2], count=1, granularity='M1')
        currentprice = dataM1['close'].iloc[-1]
        print('order', order) 
        print('orderResponse', orderResponse) 
        print('currentprice', currentprice) 

        direction = order[5]
        ip = float(order[4])
        tp = float(order[6])
        sl = float(order[7])
        fullRange = abs(tp - sl)
        tp_minus_cp = abs(tp - currentprice)
        cp_minus_sl = abs(currentprice - sl)
        cp_movement_in_percentage = (cp_minus_sl / tp_minus_cp) * 100

        print('orderResponse', orderResponse)
        print('order', order)
        print('sl', sl)
        print('currentprice', currentprice)
        print('tp_minus_cp', tp_minus_cp)
        print('cp_minus_sl', cp_minus_sl)
        print('cp_movement_in_percentage', cp_movement_in_percentage)

        total_pip_profit_expected = self.takeProfitPips * connection.pip_values[order[2]]
        total_distance_between_tp_cp_percentage = (tp_minus_cp / total_pip_profit_expected) * 100
        print('total_distance_between_tp_cp_percentage', total_distance_between_tp_cp_percentage)
        print('tp_minus_cp', tp_minus_cp)
        print('total_pip_profit_expected', total_pip_profit_expected)
        print('cp_movement_in_percentage', cp_movement_in_percentage)

        print('total_distance_between_tp_cp_percentage', total_distance_between_tp_cp_percentage)

        new_tp = None
        new_sl = None
        new_price = None

        if tp_minus_cp <= sl/3:
            new_price = currentprice
            if direction == self.buy_enum:
                new_tp = currentprice + total_pip_profit_expected
            else:
                new_tp = currentprice - total_pip_profit_expected

            # self.updateOrder(order, new_sl, new_tp, new_price)
        return True
    
    def makeTestTrade(self):
        # candles_request  = instruments()
        # response = self.client.request(candles_request)
        # print(response)
        # sys.exit()
        rocketobj = RayOfLight()
        instrument = 'EUR_USD'
        pipvalue = connection.pip_values[instrument]
        dataM2 = rocketobj.get_historical_data(instrument, count=1, granularity='M2')
        # print(dataM2)
        # current_price = dataM2['close'].iloc[-1]
        # print("current_price", current_price)

        # order = rocketobj.checkOrderActive()
        # self.updateOrder(order['order'], None, 1.15512, 1.15310)
        # sys.exit()
        resp = self.place_order('buy', 10000, instrument, pipvalue)  # Buy 10000 units
        print("resp", resp)
        sys.exit()
        self.insert_order(
                    int(resp['lastTransactionID']),
                    instrument,
                    resp['orderCreateTransaction']['units'], 
                    resp['orderFillTransaction']['price'], 
                    self.buy_enum, 
                    resp['orderCreateTransaction']['takeProfitOnFill']['price'], 
                    resp['orderCreateTransaction']['stopLossOnFill']['price'], 
                    self.order_status_pending,
                    resp['orderFillTransaction']['id']
                )
        print(resp)
        sys.exit()
        

rocketobj = RayOfLight()
i = 0
while True:
    time.sleep(1)
    i += 1
    # testtrade = rocketobj.makeTestTrade()
    # print("testTrade", testtrade)
    # sys.exit()
    order = rocketobj.checkOrderActive()
    # print("order", order)
    # sys.exit()
    # When order is active we need to track/monitor/update the order
    if(order['order'] != None and order['orderResponse'] != None): 
        #track that order
        rocketobj.monitor(order['order'], order['orderResponse'])
    # Order is not active
    else: 
        rocketobj.run_bot('M15')
        # rocketobj.run_bot('M45')
        # rocketobj.run_bot('H1')
    


    """
    Order Table Schema 
    CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    last_transaction_id INTEGER (20) NOT NULL,
    instrument VARCHAR(11) NOT NULL,
    units INTEGER NOT NULL,
    price REAL,
    direction TINY INTEGER (1),
    take_profit REAL,
    stop_loss REAL,
    status TINY INTEGER (1),
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP, fill_transaction_id INTEGER(20));
    """

