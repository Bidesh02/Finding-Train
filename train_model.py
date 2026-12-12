"""
train_model.py — Dynamic Train Arrival & Travel Time Prediction Model
Trained on real segment distances sampled across the 5,208 Indian Railways trains database.
"""

import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error
import joblib
from train_data import TRAIN_DB

print("Generating training dataset from TRAIN_DB...")
np.random.seed(42)

# Extract realistic route segment distances from the database
all_distances = []
for t_info in TRAIN_DB.values():
    dists = t_info.get("base_distances", [])
    if len(dists) > 1:
        for i in range(len(dists) - 1):
            seg_dist = dists[i + 1] - dists[i]
            if 0 < seg_dist <= 500:
                all_distances.append(seg_dist)
        if len(dists) > 3:
            all_distances.append(dists[min(5, len(dists) - 1)])
            all_distances.append(dists[-1])

if not all_distances:
    all_distances = [25, 50, 75, 100, 150, 200, 250, 300, 400]

num_records = min(100000, len(TRAIN_DB) * 20)
print(f"Generating {num_records} records based on {len(TRAIN_DB)} trains (sampled from {len(all_distances)} real route segments)...")

sampled_distances = np.random.choice(all_distances, num_records)

data = {
    'distance_to_station_km': sampled_distances,
    'current_delay_minutes': np.random.uniform(0, 180, num_records),
    'average_route_speed_kmph': np.random.uniform(40, 110, num_records),
    'weather_condition': np.random.choice([0, 1, 2], num_records),  # 0: Clear, 1: Rain, 2: Fog
    'route_congestion_level': np.random.choice([1, 2, 3, 4, 5], num_records),  # 1: Low, 5: High
}
df = pd.DataFrame(data)

# Calculate target actual travel time in minutes
base_time = (df['distance_to_station_km'] / df['average_route_speed_kmph']) * 60
weather_penalty = df['weather_condition'] * 15
congestion_penalty = df['route_congestion_level'] * 10
df['actual_travel_time_minutes'] = (
    base_time
    + df['current_delay_minutes']
    + weather_penalty
    + congestion_penalty
    + np.random.normal(0, 10, num_records)
)

# Train-test split
X = df.drop('actual_travel_time_minutes', axis=1)
y = df['actual_travel_time_minutes']
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

print("Training Random Forest Regressor...")
model = RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)
model.fit(X_train, y_train)

# Evaluate and save model
predictions = model.predict(X_test)
print(f"Model Mean Absolute Error: {mean_absolute_error(y_test, predictions):.2f} minutes")
joblib.dump(model, 'dynamic_eta_model.pkl')
print("Model successfully saved as 'dynamic_eta_model.pkl'")
