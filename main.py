from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
import os
from dotenv import load_dotenv
import httpx
import time
from datetime import datetime
import pytz  # <-- New import for timezone handling

# Load environment variables
load_dotenv()

OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")
DEFAULT_COUNTRY = os.getenv("DEFAULT_COUNTRY_CODE", "IN")

if not OPENWEATHER_API_KEY:
    raise RuntimeError("OPENWEATHER_API_KEY not set in .env file")

OPENWEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"

app = FastAPI(
    title="Weather Info API",
    description="Get current weather by city or pincode (temperature, humidity, pressure, description)"
)

# Response model
class WeatherResponse(BaseModel):
    location: str
    country: str
    temperature_c: float
    feels_like_c: float
    humidity: int
    pressure_hpa: int
    description: str
    timestamp_utc: int
    local_time: str  # <-- new field

def is_pincode(s: str) -> bool:
    return s.isdigit() and 3 <= len(s) <= 6

@app.get("/weather", response_model=WeatherResponse)
async def get_weather(location: str = Query(..., description="City name or pincode")):
    params = {"appid": OPENWEATHER_API_KEY, "units": "metric"}

    if is_pincode(location):
        params["zip"] = f"{location},{DEFAULT_COUNTRY}"
    else:
        params["q"] = location

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(OPENWEATHER_URL, params=params)

    # Handle errors
    if resp.status_code == 401:
        raise HTTPException(status_code=401, detail="Invalid API key for weather provider")
    if resp.status_code == 404:
        raise HTTPException(status_code=404, detail="Location not found")
    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=f"Error from weather provider: {resp.text}")

    data = resp.json()

    # Extract UTC timestamp
    timestamp_utc = data.get("dt", int(time.time()))

    # Convert UTC → Local (Asia/Kolkata)
    utc_time = datetime.utcfromtimestamp(timestamp_utc)
    local_tz = pytz.timezone("Asia/Kolkata")
    local_time = utc_time.replace(tzinfo=pytz.utc).astimezone(local_tz)
    local_time_str = local_time.strftime("%Y-%m-%d %H:%M:%S")

    return {
        "location": data.get("name") or location,
        "country": data.get("sys", {}).get("country", ""),
        "temperature_c": data["main"]["temp"],
        "feels_like_c": data["main"]["feels_like"],
        "humidity": data["main"]["humidity"],
        "pressure_hpa": data["main"]["pressure"],
        "description": data["weather"][0]["description"],
        "timestamp_utc": timestamp_utc,
        "local_time": local_time_str
    }

@app.get("/")
async def root():
    return {"message": "Welcome to Weather Info API. Use /weather?location=<city or pincode>"}
