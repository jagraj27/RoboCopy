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


class Rocket:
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
    def get_historical_data(self, instrument, count=100, granularity='S10'): # jagraj comment : changed granualarity from M1 -> S10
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
                'close': float(candle['mid']['c']),
                'high': float(candle['mid']['h']),
                'low': float(candle['mid']['l']),
                'open': float(candle['mid']['o']),
            })
        return pd.DataFrame(prices)

    # Function to calculate Simple Moving Average (SMA)
    def calculate_sma(self, data, window=20):
        return data['close'].rolling(window=window).mean()

    # Function to calculate Bollinger Bands
    def calculate_bollinger_bands(self, data, window=20, num_std_dev=2):
        sma = self.calculate_sma(data, window)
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

    # Define the trading strategy using SMA and Bollinger Bands
    def trading_strategy(self):
        # Get the last 100 minutes of price data
        data = self.get_historical_data(self.instrument, count=100)
    
        # Calculate SMA and Bollinger Bands
        sma = self.calculate_sma(data)
        # print(sma)
        # sys.exit('stopped')
        upper_band, lower_band = self.calculate_bollinger_bands(data)

        current_price = data['close'].iloc[-1]
        print(f"Current Price: {current_price}")
        print(f"SMA: {sma.iloc[-1]}")
        print(f"Upper Band: {upper_band.iloc[-1]}")
        print(f"Lower Band: {lower_band.iloc[-1]}")


    # Chart to show the trading data and indicators
        plt.figure(figsize=(12, 6))

        # Plot close price
        plt.plot(data['time'], data['close'], label='Close Price', color='blue', linewidth=1.5)

        # Plot Simple Moving Average (SMA)
        plt.plot(data['time'], sma, label='SMA', color='orange', linestyle='dashed', linewidth=2)

        # Plot Bollinger Bands
        plt.plot(data['time'], upper_band, label='Upper Bollinger Band', color='green', linestyle='dashed', linewidth=1.5)
        plt.plot(data['time'], lower_band, label='Lower Bollinger Band', color='red', linestyle='dashed', linewidth=1.5)

        # Highlight the current price
        plt.scatter(data['time'].iloc[-1], current_price, color='black', marker='o', label='Current Price')

        plt.title(f"{self.instrument} Trading Chart with SMA & Bollinger Bands")
        plt.xlabel('Time')
        plt.ylabel('Price')
        plt.xticks(rotation=45)
        plt.legend()
        plt.grid()
        plt.tight_layout()  # Adjust layout for better fit

        # Show the chart
        plt.show()
        sys.exit()

        # Simple strategy: Buy if price crosses below the lower band and is above SMA
        if current_price < lower_band.iloc[-1] and current_price > sma.iloc[-1]:
            print("Price is below Lower Band and above SMA, placing a Buy order")
            place_order('buy', 1000)  # Buy 1000 units
        
        # Simple strategy: Sell if price crosses above the upper band and is below SMA
        elif current_price > upper_band.iloc[-1] and current_price < sma.iloc[-1]:
            print("Price is above Upper Band and below SMA, placing a Sell order")
            place_order('sell', 1000)  # Sell 1000 units
        else:
            print("Price is within range, no action taken")

    # Main function to run the bot
    def run_bot(self):
        while True:
            self.trading_strategy()
           

    
rocketobj = Rocket()
rocketobj.run_bot()
time.sleep(60)  # Run the strategy every 60 seconds
    # if __name__ == "__main__":
    #     run_bot()
