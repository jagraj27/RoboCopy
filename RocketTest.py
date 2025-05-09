import oandapyV20 
import oandapyV20.endpoints as endpoints
import oandapyV20.endpoints.instruments as instruments
from oandapyV20.endpoints.instruments import InstrumentsCandles
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import time
import sys
import os
import connection


class RocketTest:
    buy_enum = 1
    sell_enum = 2

    buy_current_status = 0
    sell_current_status = 0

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

    # Function to get historical data for the currency pair
    def get_historical_data(self, instrument, count=2000, granularity='M1'): # jagraj comment : changed granualarity from M1 -> S10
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
    
    def calculate_ema(self, data, price_column='close', window=20):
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
    def calculate_bollinger_bands(self, data, window=20, num_std_dev=2):
        # sma = self.calculate_sma(data, window) //commented this code because I want to use ema instead of sma for bollinger bands date : 30 april 2025
        sma = self.calculate_ema(data) # to use ema for calculation date : 30 april 2025
        rolling_std = data['close'].rolling(window=window).std()
        upper_band = sma + (rolling_std * num_std_dev)
        lower_band = sma - (rolling_std * num_std_dev)
        return upper_band, lower_band

    # Function to place an order (Buy or Sell)
    def place_order(self,order_type, units):
        data = {
            "order": {
                "units": units,
                "instrument": self.instrument,
                "timeInForce": "FOK",
                "type": "MARKET",
                "positionFill": "DEFAULT"
            }
        }
        if order_type.lower() == 'buy':
            data["order"]["units"] = abs(units)
        elif order_type.lower() == 'sell':
            data["order"]["units"] = -abs(units)

        response = self.client.request(endpoints.Order.Create(self.account_id, data))
        return response
    
    def calculate_rsi(self, data, period=10):
        delta = data['close'].diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)

        avg_gain = gain.rolling(window=period).mean()
        avg_loss = loss.rolling(window=period).mean()

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))

        return rsi

    # Define the trading strategy using SMA and Bollinger Bands
    def trading_strategy(self):
        # Get the last 100 minutes of price data
        data = self.get_historical_data(self.instrument, count=30)
    
        # Calculate SMA and Bollinger Bands
        sma = self.calculate_sma(data)
        # print(sma)
        # sys.exit('stopped')
        upper_band, lower_band = self.calculate_bollinger_bands(data)

        ema_short = self.calculate_ema(data, 'close', 10)
        ema_long = self.calculate_ema(data, 'close', 30)
        ema = self.calculate_ema(data, 'close', 20)


        ema_rsi = self.calculate_rsi(data)
        

        current_price = data['close'].iloc[-1]
        # print(f"Current Price: {current_price}")
        # print(f"SMA: {sma.iloc[-1]}")
        # print(f"Upper Band: {upper_band.iloc[-1]}")
        # print(f"Lower Band: {lower_band.iloc[-1]}")

        # print(ema_rsi)
        print(current_price)
        print(lower_band.iloc[-1])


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

        
        # Simple strategy: Buy if price crosses below the lower band and is above SMA
        if current_price < lower_band.iloc[-1] and current_price > sma.iloc[-1]:
            print("Price is below Lower Band and above SMA, placing a Buy order")
            # place_order('buy', 1000)  # Buy 1000 units
        
        # Simple strategy: Sell if price crosses above the upper band and is below SMA
        elif current_price > upper_band.iloc[-1] and current_price < sma.iloc[-1]:
            print("Price is above Upper Band and below SMA, placing a Sell order")
            # place_order('sell', 1000)  # Sell 1000 units
        else:
            print("Price is within range, no action taken")

    # Main function to run the bot
    def run_bot(self):
        while True:
            self.trading_strategy()

    def test_trade(self, currentvalue, tradeDirection):
        if self.buy_current_status > 0 or self.sell_current_status > 0:
            return None
        if tradeDirection == self.buy_enum:
            print("🔼 BUY signal!")
            # print(currentvalue)
            self.buy_current_status = currentvalue
        elif tradeDirection == self.sell_enum:
            print("🔽 SELL signal!")
            # print(currentvalue)
            self.sell_current_status = currentvalue

# this function must be modified for different currency pairs
    def checkPipDifference(self, currentvalue):
        if(self.buy_current_status > 0):
            # print('self.buy_current_status - currentvalue')
            # print(self.buy_current_status - currentvalue)
            return (self.buy_current_status - currentvalue) / 0.0001

        if(self.sell_current_status > 0):
            # print('currentvalue - self.sell_current_status')
            # print(currentvalue - self.sell_current_status)
            return (currentvalue - self.sell_current_status) / 0.0001
        
        return None
        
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


    def run_local_data(self):
        tickdata_in = pd.read_csv('history.csv')
        tickdata_in['completeTime'] = pd.to_datetime(tickdata_in['date'] + ' ' + tickdata_in['time'])
        tickdata_in.set_index('completeTime', inplace=True)

        
        # Only select the last 2 hours
        cutoff_time = tickdata_in.index.max() - pd.DateOffset(days=3)
        tickdata = tickdata_in[tickdata_in.index >= cutoff_time]
        

        # Resample to 1-minute data
        minute_data = tickdata.resample('1min').agg({
            'open': 'first',
            'high': 'max',
            'low': 'min',
            'close': 'last',
            'volume': 'sum'
        }).dropna()
        minute_data.reset_index(inplace=True)

        if len(minute_data) < 30:
            print("Not enough minute data to calculate indicators.")
            return

        # Restrict all future plotting to the last 2 hours (ensures proper axis)
        plot_data = minute_data[minute_data['completeTime'] >= cutoff_time]

        tick_df = tickdata.reset_index()
        last_valid_tick = None
        
        for _, tick in tick_df.iterrows():
            current_time = tick['completeTime']
            past_30_min = tick_df[
                (tick_df['completeTime'] <= current_time) & 
                (tick_df['completeTime'] >= current_time - pd.Timedelta(minutes=30))
            ]
            if len(past_30_min) >= 30:
                last_valid_tick = tick

                sma = self.calculate_sma(plot_data)
                ema_short = self.calculate_ema(plot_data, 'close', 10)
                ema_long = self.calculate_ema(plot_data, 'close', 30)
                ema = self.calculate_ema(plot_data, 'close', 20)
                upper_band, lower_band = self.calculate_bollinger_bands(past_30_min)
                ema_rsi = self.calculate_rsi(past_30_min)

                current_price = tick['close']

                self.calculate_trade(current_price)

                
                # Check buy/sell conditions
                if current_price < lower_band.iloc[-1] and ema_rsi.iloc[-1] < 30:
                    self.test_trade(current_price,self.buy_enum)
                    # print(current_price)
                    # print(lower_band.iloc[-1])
                    # print(ema_rsi.iloc[-1])
                    # print("🔼 BUY signal!")
                elif current_price > upper_band.iloc[-1] and ema_rsi.iloc[-1] > 70:
                    self.test_trade(current_price,self.sell_enum)
                    # print(current_price)
                    # print(lower_band.iloc[-1])
                    # print(ema_rsi.iloc[-1])
                    # print("🔽 SELL signal!")

        # if last_valid_tick is not None:
        #     current_time = last_valid_tick['completeTime']
        #     past_30_min = plot_data[
        #         (plot_data['completeTime'] <= current_time) & 
        #         (plot_data['completeTime'] >= current_time - pd.Timedelta(minutes=30))
        #     ]
        #     current_price = last_valid_tick['close']

        #     # Indicators calculated on 2-hour range
        #     sma = self.calculate_sma(plot_data)
        #     ema_short = self.calculate_ema(plot_data, 'close', 10)
        #     ema_long = self.calculate_ema(plot_data, 'close', 30)
        #     ema = self.calculate_ema(plot_data, 'close', 20)
        #     upper_band, lower_band = self.calculate_bollinger_bands(plot_data)
        #     ema_rsi = self.calculate_rsi(plot_data)

        #     # Check buy/sell conditions
        #     if current_price < lower_band.iloc[-1] and ema_rsi.iloc[-1] < 30:
        #         print("🔼 BUY signal!")
        #     elif current_price > upper_band.iloc[-1] and ema_rsi.iloc[-1] > 70:
        #         print("🔽 SELL signal!")
        #     else:
        #         print("⏸️ Hold / No action")

           

    
rocketobj = RocketTest()
# rocketobj.run_bot()
# time.sleep(5)  # Run the strategy every 60 seconds
    # if __name__ == "__main__":
# rocketobj.run_bot()
rocketobj.run_local_data()


    
















# print(tickdata.head(10))
# sys.exit()
# # print(tickdata)
# # for index in range(10):
# for index, row in tickdata.head(50).iterrows():
#     print(row['date'])
#     print(row['time'])
#     # timestamp = row['time']
#     # bid = row['bid']
#     # ask = row['ask']
#     # price = row['price']
#     # volume = row['volume']