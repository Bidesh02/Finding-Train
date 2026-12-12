import streamlit as st
import requests

# Set up the dashboard interface
st.set_page_config(page_title="Indian Railways ETA Dashboard", layout="centered")
st.title("🚆 Dynamic ETA Control Room")
st.write("Simulate real-time train conditions to get AI-powered ETA forecasts.")

st.markdown("### Live Train Telemetry")
col1, col2 = st.columns(2)

with col1:
    train_num = st.text_input("Train Number", "12801 (Purushottam Exp)")
    station = st.text_input("Next Station Code", "NDLS")
    distance = st.slider("Distance to Station (km)", 5.0, 500.0, 150.0)
    speed = st.slider("Average Speed (km/h)", 40.0, 130.0, 75.0)

with col2:
    delay = st.slider("Current Delay (mins)", 0.0, 300.0, 20.0)
    weather_map = {"Clear": 0, "Rain": 1, "Fog": 2}
    weather = st.selectbox("Weather Condition", options=list(weather_map.keys()))
    congestion = st.slider("Downstream Track Congestion (1=Low, 5=High)", 1, 5, 2)

# Button to trigger API call
if st.button("Forecast Dynamic ETA", type="primary"):
    # Payload matching the FastAPI schema
    payload = {
        "train_number": train_num,
        "station_code": station,
        "distance_to_station_km": distance,
        "current_delay_minutes": delay,
        "average_route_speed_kmph": speed,
        "weather_condition": weather_map[weather],
        "route_congestion_level": congestion
    }
    
    try:
        # Call the local FastAPI backend
        response = requests.post("http://127.0.0.1:8000/predict_eta", json=payload)
        response.raise_for_status()
        result = response.json()
        
        # Display Results
        st.divider()
        st.success(f"**Predicted Arrival Time:** {result['dynamic_eta_timestamp']}")
        
        st.metric(label="Time Remaining", value=f"{result['predicted_travel_time_remaining_mins']} mins")
        if result['status'] == "Delayed":
            st.error(f"Status: {result['status']}")
        else:
            st.info(f"Status: {result['status']}")
            
    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to the ETA API. Make sure api.py is running on port 8000!")