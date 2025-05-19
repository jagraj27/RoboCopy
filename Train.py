import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
import ta  # technical analysis library


class Train:
	def __init__(self):
		self.start = 1

	def myMain(self):
		df = self.loanHistoricalData()
		# Step 2: Compute technical indicators using 'ta' library
		df['rsi'] = ta.momentum.RSIIndicator(close=df['close']).rsi()
		df['ema_10'] = ta.trend.EMAIndicator(close=df['close'], window=10).ema_indicator()
		df['ema_30'] = ta.trend.EMAIndicator(close=df['close'], window=30).ema_indicator()
		bb = ta.volatility.BollingerBands(close=df['close'])
		df['bb_upper'] = bb.bollinger_hband()
		df['bb_lower'] = bb.bollinger_lband()
		
		# Step 3: Define target variable (1 if price goes up, 0 if down)
		df['target'] = (df['close'].shift(-1) > df['close']).astype(int)

		# Step 4: Drop NaNs and prepare dataset
		df.dropna(inplace=True)
		features = ['rsi', 'ema_10', 'ema_30', 'bb_upper', 'bb_lower']
		X = df[features]
		y = df['target']

		# Step 5: Train/test split and model training
		X_train, X_test, y_train, y_test = train_test_split(X, y, shuffle=False, test_size=0.2)
		model = RandomForestClassifier(n_estimators=100, random_state=42)
		model.fit(X_train, y_train)

		# Step 6: Predict and evaluate
		y_pred = model.predict(X_test)
		accuracy = accuracy_score(y_test, y_pred)
		print(f"Prediction Accuracy: {accuracy:.2f}")

		# Step 7: Predict the next move
		latest_data = df[features].iloc[-1:]
		prediction = model.predict(latest_data)[0]
		print("📈 Next move prediction:", "UP" if prediction == 1 else "DOWN")


	# Step 1: Load historical data
	def loanHistoricalData(Self):
		df = pd.read_csv("history.csv")  # columns should include 'date', 'time', 'open', 'high', 'low', 'close', 'volume'
		df['datetime'] = pd.to_datetime(df['date'] + ' ' + df['time'])
		df.set_index('datetime', inplace=True)
		df = df.between_time("08:00", "22:00")
		return df
    

TrainInstance = Train()

TrainInstance.myMain()