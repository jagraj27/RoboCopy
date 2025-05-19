import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
import ta  # technical analysis library
from datetime import datetime
import joblib


class Train:
    def __init__(self):
        self.pip_diff = 0.0001  # pip value for most USD pairs
        self.tp_pips = 8
        self.sl_pips = 4

    def myMain(self):
        df = self.load_historical_data()

        # Technical indicators
        df['rsi'] = ta.momentum.RSIIndicator(close=df['close']).rsi()
        df['ema_10'] = ta.trend.EMAIndicator(close=df['close'], window=10).ema_indicator()
        df['ema_30'] = ta.trend.EMAIndicator(close=df['close'], window=30).ema_indicator()
        bb = ta.volatility.BollingerBands(close=df['close'])
        df['bb_upper'] = bb.bollinger_hband()
        df['bb_lower'] = bb.bollinger_lband()

        # Price action features
        df['candle_size'] = df['high'] - df['low']
        df['price_vs_ema'] = df['close'] - df['ema_10']
        df['momentum'] = (df['close'] - df['open']) / df['open']

        df.dropna(inplace=True)

        # Generate TP vs SL target
        df['target'] = [
            self.label_tp_vs_sl(df.iloc[i], df['high'].iloc[i+1:i+11], df['low'].iloc[i+1:i+11])
            if i+11 < len(df) else np.nan
            for i in range(len(df))
        ]

        df.dropna(inplace=True)

        features = ['rsi', 'ema_10', 'ema_30', 'bb_upper', 'bb_lower', 'candle_size', 'price_vs_ema', 'momentum']
        # X = df[features]
        # y = df['target']

        train_df, test_df = self.get_last_year_train_test_split(df)

        X_train = train_df[features]
        y_train = train_df['target']

        X_test = test_df[features]
        y_test = test_df['target']

        # X_train, X_test, y_train, y_test = train_test_split(X, y, shuffle=False, test_size=0.2)
        model = RandomForestClassifier(n_estimators=100, random_state=42, class_weight="balanced")
        model.fit(X_train, y_train)

        # Save the model
        joblib.dump(model, "trade_direction_model.pkl")

        y_pred = model.predict(X_test)
        accuracy = accuracy_score(y_test, y_pred)
        print(f"Prediction Accuracy: {accuracy:.2f}")

        latest_data = df[features].iloc[-1:]
        prediction = model.predict(latest_data)[0]
        print("📈 Next move prediction:", "TP hit first" if prediction == 1 else "SL hit first")

    def label_tp_vs_sl(self, row, future_highs, future_lows):
        entry_price = row['close']
        tp_price = entry_price + self.tp_pips * self.pip_diff
        sl_price = entry_price - self.sl_pips * self.pip_diff
        for high, low in zip(future_highs, future_lows):
            if high >= tp_price:
                return 1
            elif low <= sl_price:
                return 0
        return np.nan

    def load_historical_data(self):
        df = pd.read_csv("history.csv")
        df['datetime'] = pd.to_datetime(df['date'] + ' ' + df['time'])
        df.set_index('datetime', inplace=True)
        df = df.between_time("13:00", "17:00")  # London-New York overlap
        return df
    
    def get_last_year_train_test_split(self, df):
        last_year = datetime.now().year - 1

        # Training: Jan to Oct
        train_df = df[(df.index.year == last_year) & (df.index.month <= 10)]

        # Testing: Nov to Dec
        test_df = df[(df.index.year == last_year) & (df.index.month >= 11)]

        return train_df, test_df


TrainInstance = Train()
TrainInstance.myMain()