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


class RockPaper:

    buy_enum = 1
    sell_enum = 2

    buy_current_status = 0
    sell_current_status = 0
    active_order = 0

    total_pip_profit = 0

    


    def __init__(self):
        # print(os.getcwd())
        # Set up your OANDA account detail
        self.account_id = connection.oanda_account_id_global  # Access variables using config.VARIABLE_NAME
        self.access_token = connection.oanda_access_token_global
        self.client = oandapyV20.API(access_token=self.access_token)

        # print(dir(connection))
        # Define the currency pair you want to trade
        self.instrument = connection.currency_pair_global
        self.pip_value = connection.pip_values[connection.currency_pair_global]
        self.model = joblib.load("trade_direction_model.pkl")
        self.features = ['rsi', 'ema_10', 'ema_30', 'bb_upper', 'bb_lower', 'candle_size', 'price_vs_ema', 'momentum']   

    # Function to get historical data for the currency pair
    def get_historical_data(self, instrument, count=50, granularity='M1'): # jagraj comment : changed granualarity from M1 -> S10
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
            })
        return pd.DataFrame(prices)

    # Function to calculate Simple Moving Average (SMA)
    def calculate_sma(self, data, window=20):
        return data['close'].rolling(window=window).mean()
    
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

    # Function to calculate Bollinger Bands
    def calculate_bollinger_bands(self, data, window=10, num_std_dev=2):
        # sma = self.calculate_sma(data, window) //commented this code because I want to use ema instead of sma for bollinger bands date : 30 april 2025
        sma = self.calculate_sma(data) # to use ema for calculation date : 30 april 2025
        rolling_std = data['close'].rolling(window=window).std()
        upper_band = sma + (rolling_std * num_std_dev)
        lower_band = sma - (rolling_std * num_std_dev)
        return upper_band, lower_band

    # Function to place an order (Buy or Sell)
    def place_order(self,order_type, units, currentprice):
        takeprofit = self.calculateTakeProfit(order_type, 8, currentprice)
        stoploss = self.calculateStopLoss(order_type, 4, currentprice)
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
    
    def calculate_rsi(self, data, period=10):
        delta = data['close'].diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)

        avg_gain = gain.rolling(window=period).mean()
        avg_loss = loss.rolling(window=period).mean()

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))

        return rsi
    
    def test_trade(self, currentvalue, tradeDirection):
        if self.active_order > 0:
            return None
        if tradeDirection == self.buy_enum:
            print("🔼 BUY signal!")
            # print(currentvalue)
            resp = self.place_order('buy', 10000, currentvalue)  # Buy 1000 units
            print(resp)
            self.active_order = int(resp['lastTransactionID']) if (int(resp['lastTransactionID']) > 0) else 0
            print('lasttransactionid')
            print(self.active_order)
            # self.buy_current_status = currentvalue
        elif tradeDirection == self.sell_enum:
            print("🔽 SELL signal!")
            # print(currentvalue)
            resp = self.place_order('sell', 10000, currentvalue)  # Buy 1000 units
            print(resp)
            self.active_order = int(resp['lastTransactionID']) if (int(resp['lastTransactionID']) > 0) else 0
            print('lasttransactionid')
            print(self.active_order)
            # self.sell_current_status = currentvalue

# this function must be modified for different currency pairs
    def checkPipDifference(self, currentvalue):
        if(self.buy_current_status > 0):
            # print('self.buy_current_status - currentvalue')
            # print(self.buy_current_status - currentvalue)
            return (self.buy_current_status - currentvalue) / self.pip_value

        if(self.sell_current_status > 0):
            # print('currentvalue - self.sell_current_status')
            # print(currentvalue - self.sell_current_status)
            return (currentvalue - self.sell_current_status) / self.pip_value
        
        return None
    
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

    def calculate_trade(self, currentvalue):
            difference = self.checkPipDifference(currentvalue)
            # if(difference != None and difference > 0):
                # print(difference)
                # sys.exit()
            if(difference):                
                self.exitTrade(currentvalue,difference)
            print('difference')
            print(difference)
            print('totalpipprofit')
            print(self.total_pip_profit)

    # Define the trading strategy using SMA and Bollinger Bands
    def trading_strategy(self):
        # Get the last 100 minutes of price data
        # response = {'orderCreateTransaction': {'id': '62', 'accountID': '101-002-29626641-001', 'userID': 29626641, 'batchID': '62', 'requestID': '61369591858644099', 'time': '2025-05-09T00:03:22.900984486Z', 'type': 'MARKET_ORDER', 'instrument': 'EUR_USD', 'units': '1000', 'timeInForce': 'FOK', 'positionFill': 'DEFAULT', 'takeProfitOnFill': {'price': '1.12304', 'timeInForce': 'GTC'}, 'stopLossOnFill': {'price': '1.12264', 'timeInForce': 'GTC', 'triggerMode': 'TOP_OF_BOOK'}, 'reason': 'CLIENT_ORDER'}, 'orderFillTransaction': {'id': '63', 'accountID': '101-002-29626641-001', 'userID': 29626641, 'batchID': '62', 'requestID': '61369591858644099', 'time': '2025-05-09T00:03:22.900984486Z', 'type': 'ORDER_FILL', 'orderID': '62', 'instrument': 'EUR_USD', 'units': '1000', 'requestedUnits': '1000', 'price': '1.12303', 'pl': '0.0000', 'quotePL': '0', 'financing': '0.0000', 'baseFinancing': '0', 'commission': '0.0000', 'accountBalance': '100000.4878', 'gainQuoteHomeConversionFactor': '1.38529870', 'lossQuoteHomeConversionFactor': '1.39922130', 'guaranteedExecutionFee': '0.0000', 'quoteGuaranteedExecutionFee': '0', 'halfSpreadCost': '0.1323', 'fullVWAP': '1.12303', 'reason': 'MARKET_ORDER', 'tradeOpened': {'price': '1.12303', 'tradeID': '63', 'units': '1000', 'guaranteedExecutionFee': '0.0000', 'quoteGuaranteedExecutionFee': '0', 'halfSpreadCost': '0.1323', 'initialMarginRequired': '81.2937'}, 'fullPrice': {'closeoutBid': '1.12275', 'closeoutAsk': '1.12312', 'timestamp': '2025-05-09T00:03:21.919158724Z', 'bids': [{'price': '1.12284', 'liquidity': '500000'}, {'price': '1.12283', 'liquidity': '2500000'}, {'price': '1.12282', 'liquidity': '2000000'}, {'price': '1.12281', 'liquidity': '5000000'}, {'price': '1.12278', 'liquidity': '10000000'}, {'price': '1.12275', 'liquidity': '10000000'}], 'asks': [{'price': '1.12303', 'liquidity': '500000'}, {'price': '1.12304', 'liquidity': '500000'}, {'price': '1.12305', 'liquidity': '2000000'}, {'price': '1.12306', 'liquidity': '2000000'}, {'price': '1.12307', 'liquidity': '5000000'}, {'price': '1.12309', 'liquidity': '10000000'}, {'price': '1.12312', 'liquidity': '10000000'}]}, 'homeConversionFactors': {'gainQuoteHome': {'factor': '1.38529870'}, 'lossQuoteHome': {'factor': '1.39922130'}, 'gainBaseHome': {'factor': '1.55552330'}, 'lossBaseHome': {'factor': '1.57115670'}}}, 'relatedTransactionIDs': ['62', '63', '64', '65'], 'lastTransactionID': '65'}
        # print(response['lastTransactionID'])
        # sys.exit()
        data = self.get_historical_data(self.instrument, count=30)
        
    
        # Calculate SMA and Bollinger Bands
        sma = self.calculate_sma(data)
        # print(sma)
        # sys.exit('stopped')
        upper_band, lower_band = self.calculate_bollinger_bands(data)

        
        # return

        ema_short = self.calculate_ema(data, 'close', 10)
        ema_long = self.calculate_ema(data, 'close', 30)
        ema = self.calculate_ema(data, 'close', 20)


        ema_rsi = self.calculate_rsi(data)
        

        current_price = data['close'].iloc[-1]
        lb = lower_band.iloc[-1]
        ub = upper_band.iloc[-1]
        rsi = ema_rsi.iloc[-1]
        bollingerbandwidthinpips = ((ub - lb)/self.pip_value)
        ema_short_now = ema_short.iloc[-1]
        ema_long_now = ema_long.iloc[-1]
        ema_short_prev = ema_short.iloc[-2]
        ema_long_prev = ema_long.iloc[-2]
        # Price action features
        candle_size = (data['high'].iloc[-1] - data['low'].iloc[-1])
        price_vs_ema = (data['close'].iloc[-1] - ema_short_now)
        momentum = (data['close'].iloc[-1] - data['open'].iloc[-1]) / data['open'].iloc[-1]
        print('current_price =>', current_price)
        print('upper_band =>', ub)
        print('lower_band=>', lb)
        print('bollingerbandwidthinpips', bollingerbandwidthinpips)

        input_data = pd.DataFrame([{
        'rsi': rsi,
        'ema_10': ema_short_now,
        'ema_30': ema_long_now,
        'bb_upper': ub,
        'bb_lower': lb,
        'candle_size' : candle_size,
        'price_vs_ema' : price_vs_ema,
        'momentum' : momentum,
        }])[self.features]

        prediction = self.model.predict(input_data)[0]
        print("🤖 ML Prediction:", "UP" if prediction == 1 else "DOWN")
        
        # return
        # self.calculate_trade(current_price)

        # resp = self.place_order('buy', 1000, current_price)  # Buy 1000 units
        # print(resp)

        # sys.exit()
        
        # Check buy/sell conditions
        if prediction == 1:
            self.test_trade(current_price,self.buy_enum)
            # print(current_price)
            # print(lower_band.iloc[-1])
            # print(ema_rsi.iloc[-1])
            # print("🔼 BUY signal!")
        elif prediction == 0:
            self.test_trade(current_price,self.sell_enum)
            # print(current_price)
            # print(lower_band.iloc[-1])
            # print(ema_rsi.iloc[-1])
            # print("🔽 SELL signal!")




        # print(f"Current Price: {current_price}")
        # print(f"SMA: {sma.iloc[-1]}")
        # print(f"Upper Band: {upper_band.iloc[-1]}")
        # print(f"Lower Band: {lower_band.iloc[-1]}")


    # # Chart to show the trading data and indicators
    #     plt.figure(figsize=(12, 6))

    #     # Plot close price
    #     plt.plot(data['time'], data['close'], label='Close Price', color='blue', linewidth=1.5)

    #     # Plot Simple Moving Average (SMA)
    #     plt.plot(data['time'], sma, label='SMA', color='orange', linestyle='dashed', linewidth=2)

    #     # Plot Exponential Moving Average (EMA)
    #     plt.plot(data['time'], ema_short, label='EMA Short', color='purple', linestyle='dashed', linewidth=2)
    #     plt.plot(data['time'], ema_long, label='EMA Long', color='magenta', linestyle='dashed', linewidth=2)

    #     # Plot Bollinger Bands
    #     plt.plot(data['time'], upper_band, label='Upper Bollinger Band', color='green', linestyle='dashed', linewidth=1.5)
    #     plt.plot(data['time'], lower_band, label='Lower Bollinger Band', color='red', linestyle='dashed', linewidth=1.5)

    #     # Highlight the current price
    #     plt.scatter(data['time'].iloc[-1], current_price, color='black', marker='o', label='Current Price')

    #     plt.title(f"{self.instrument} Trading Chart with SMA & Bollinger Bands")
    #     plt.xlabel('Time')
    #     plt.ylabel('Price')
    #     plt.xticks(rotation=45)
    #     plt.legend()
    #     plt.grid()
    #     plt.tight_layout()  # Adjust layout for better fit

    #     # Show the chart
    #     plt.show()
    #     sys.exit()

        # Create two subplots: one for price chart, one for volume
        # fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True, gridspec_kw={'height_ratios': [3, 1]})
        # fig, (ax1, ax2, ax3, ax4) = plt.subplots(4, 1, figsize=(20, 15), sharex=True, gridspec_kw={'height_ratios': [3, 1, 1, 3]})

        # # --- Price Chart (Top)
        # ax1.plot(data['time'], data['close'], label='Close Price', color='blue', linewidth=1.5)
        # ax1.plot(data['time'], sma, label='SMA', color='orange', linestyle='dashed', linewidth=2)
        # ax1.plot(data['time'], ema_short, label='EMA Short', color='purple', linestyle='dashed', linewidth=2)
        # ax1.plot(data['time'], ema_long, label='EMA Long', color='magenta', linestyle='dashed', linewidth=2)
        # ax1.plot(data['time'], upper_band, label='Upper Bollinger Band', color='green', linestyle='dashed', linewidth=1.5)
        # ax1.plot(data['time'], lower_band, label='Lower Bollinger Band', color='red', linestyle='dashed', linewidth=1.5)
        # ax1.scatter(data['time'].iloc[-1], current_price, color='black', marker='o', label='Current Price')

        # ax1.set_ylabel('Price')
        # ax1.set_title(f"{self.instrument} Trading Chart with SMA & Bollinger Bands")
        # ax1.legend()
        # ax1.grid(True)

        # # --- Volume Chart (Bottom)
        # ax2.bar(data['time'], data['volume'], color='gray', alpha=0.4)
        # ax2.set_ylabel('Volume')
        # ax2.set_xlabel('Time')
        # ax2.grid(True)

        # # RSI Chart
        # ax3.plot(data['time'], ema_rsi, label='RSI', color='orange')
        # ax3.axhline(70, color='red', linestyle='--', label='Overbought (70)')
        # ax3.axhline(30, color='green', linestyle='--', label='Oversold (30)')
        # ax3.set_title('Relative Strength Index (RSI)')
        # ax3.set_ylabel('RSI')
        # ax3.set_xlabel('Time')
        # ax3.grid(True)
        # ax3.legend()

        # ax4.plot(data['time'], data['close'], label='Close Price', color='blue', linewidth=1.5)
        # # ax4.plot(data['time'], sma, label='SMA', color='orange', linestyle='dashed', linewidth=2)
        # # ax4.plot(data['time'], ema_short, label='EMA Short', color='purple', linestyle='dashed', linewidth=2)
        # ax4.plot(data['time'], ema, label='EMA', color='magenta', linestyle='dashed', linewidth=2)
        # ax4.plot(data['time'], upper_band, label='Upper Bollinger Band', color='green', linestyle='dashed', linewidth=1.5)
        # ax4.plot(data['time'], lower_band, label='Lower Bollinger Band', color='red', linestyle='dashed', linewidth=1.5)
        # # ax4.scatter(data['time'].iloc[-1], current_price, color='black', marker='o', label='Current Price')

        # plt.xticks(rotation=45)
        # plt.tight_layout()
        # plt.show()
        # sys.exit()

    def checkOrderActive(self):
        if(self.active_order > 0):
            client = oandapyV20.API(access_token=self.access_token)
            request = OrderDetails(accountID=self.account_id, orderID=self.active_order)
            client.request(request)
            orderstatus = request.response
            # print(orderstatus['order']['state'])
            # sys.exit()
            if(orderstatus['order']['state'] != 'PENDING'):
                self.active_order = 0
                return False
            return True
        else:
            return False
        
        

    # Main function to run the bot
    def run_bot(self):
        # while True:
        self.trading_strategy()
           

    
rocketobj = RockPaper()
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
        rocketobj.run_bot()
    
