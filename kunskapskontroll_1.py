import datetime as dt
import time
import keyboard
import logging
import sqlite3
import openmeteo_requests
import pandas as pd
import requests_cache
from retry_requests import retry
from zoneinfo import ZoneInfo

# Loggning 
logging.basicConfig(
    filename="script.log",
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)


def vanta_pa_starttid():
    """Frågar användaren om starttimme, sen väntar skriptet till angiven timme. ESC avbryter."""
    start_tid = None
    try:
        while start_tid is None:
            start_timme = input("Vilken timme ska skriptet börja (0-23)? ")
            
            if not start_timme.isdigit():
                print("\n Du måste skriva ett klockslag i siffror!\n")
                logging.info("Användaren anger felaktiga tecken.")
                continue
            
            start_timme = int(start_timme)
            
            if 0 <= start_timme <= 23:
                start_tid = start_timme
            else:
                print("\nFelaktigt klockslag, prova ange hela timmar!\n")
                logging.info("Användaren anger felaktiga klockslag.")
                
        print(f"\n Skriptet väntar till klockan {start_tid}:00 ... håll in ESC för att avbryta\n")
        
        while dt.datetime.now().hour < start_tid:
            if keyboard.is_pressed("esc"):
                print("\nAvbrutet med ESC.")
                logging.info("Skriptet avbröts med ESC innan starttid.")
                return False
            time.sleep(1)
        return True
    except KeyboardInterrupt:
        print("Skriptet avbröts manuellt")
        logging.info("Skriptet avbröts innan starttid.")
        return False
    except Exception as e:
        logging.exception("Fel i vanta_pa_starttid")
        return False


def hamta_data():
    """Hämtar väderdata från Open-Meteo och returnerar en DataFrame."""
    try:
        # Hämta aktuell tid och sätter en variabel med föregående dygn och nuvarande timme och formatterar dem till API
        nu = dt.datetime.now()
        slut_datum = nu.strftime("%Y-%m-%d")
        start_datum = (nu - dt.timedelta(days=1)).strftime("%Y-%m-%d")
        
        # Sätt tidszon, dagens datum och nuvarande timme
        TZ = ZoneInfo("Europe/Berlin")
        timme_nu = dt.datetime.now(TZ).hour
        dag_nu = dt.datetime.now(TZ).date()
        
        # Själva hämtningen tagen från Open Meteo, men med några egna variabler
        cache_session = requests_cache.CachedSession(".cache", expire_after=3600)
        retry_session = retry(cache_session, retries=5, backoff_factor=0.2)
        openmeteo = openmeteo_requests.Client(session=retry_session)
        
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": 59.8376,
            "longitude": 13.143,
            "hourly": "temperature_2m",
            "timezone": "Europe/Berlin",
            "start_date": start_datum,
            "end_date": slut_datum,
        }
        responses = openmeteo.weather_api(url, params=params)
        response = responses[0]
        
        hourly = response.Hourly()
        temp = hourly.Variables(0).ValuesAsNumpy()
        
        dt_index = pd.date_range(
            start=pd.to_datetime(hourly.Time(), unit="s", utc=True),
            end=pd.to_datetime(hourly.TimeEnd(), unit="s", utc=True),
            freq=pd.Timedelta(seconds=hourly.Interval()),
            inclusive="left"
        ).tz_convert(TZ)
        
        df = pd.DataFrame({
            "datetime_ts": dt_index,
            "temp": temp
        })
        
        # Filtrera: alla timmar för tidigare dag, men bara till innevarande timme för att inte hämta prognoser
        df = df[(df["datetime_ts"].dt.date < dag_nu) |
                ((df["datetime_ts"].dt.date == dag_nu) & (df["datetime_ts"].dt.hour <= timme_nu))]
        
        df["datetime"] = df["datetime_ts"].dt.strftime("%Y-%m-%d %H:%M")
        df["date"] = df["datetime_ts"].dt.strftime("%Y-%m-%d")
        df["time"] = df["datetime_ts"].dt.strftime("%H:%M")
        
        return df[["datetime", "date", "time", "temp"]]
    except Exception:
        logging.exception("Fel vid hämtning av väderdata")
        return pd.DataFrame()


def spara_till_sqlite(df_to_save, db_path="väder_data.db"):
    """Sparar väderdata till SQLite, men bara om den är ny."""
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS temp_per_timme (
            datetime TEXT PRIMARY KEY,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            temp REAL
        )
        """)
        conn.commit()
        cur.execute("SELECT MAX(datetime) FROM temp_per_timme")
        senaste = cur.fetchone()[0]
        
        if senaste is not None:
            nya_rader = df_to_save[df_to_save["datetime"] > senaste]
        else:
            nya_rader = df_to_save
            
        if not nya_rader.empty:
            nya_rader.to_sql("temp_per_timme", conn, if_exists="append", index=False)
            conn.commit()
            logging.info(f"{len(nya_rader)} nya rader sparades (senaste i DB var: {senaste})")
            print(f"{len(nya_rader)} nya rader sparades till databasen.")
        else:
            print("Inga nya rader att spara.")
            logging.info("Inga nya rader att spara.")
            
        conn.close()
    except Exception:
        logging.exception("Fel vid sparande till SQLite")


if __name__ == "__main__":
    if vanta_pa_starttid():
        df_vader = hamta_data()
        if not df_vader.empty:
            print("\nTimdata (fram till nuvarande timme idag)\n", df_vader)
            spara_till_sqlite(df_vader)
        else:
            print("Ingen data hämtades.")

