import sqlite3
import pandas as pd
import kunskapskontroll_1


def test_data_format():
    """Kontrollerar att hamta_data returnerar en DataFrame med förväntade kolumner."""
    df = kunskapskontroll_1.hamta_data()
    assert isinstance(df, pd.DataFrame)
    assert set(["datetime", "date", "time", "temp"]).issubset(df.columns)


def test_sqlite(tmp_path):
    """Kontrollerar att spara_till_sqlite sparar rader i databasen."""
    db_path = tmp_path / "test_väder.db"
    test_df = pd.DataFrame({
        "datetime": ["2025-08-28 12:00", "2025-08-28 13:00"],
        "date": ["2025-08-28", "2025-08-28"],
        "time": ["12:00", "13:00"],
        "temp": [20.5, 21.0]
    })
    
    kunskapskontroll_1.spara_till_sqlite(test_df, db_path=str(db_path))
    
    # Kolla så att data sparats
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM temp_per_timme")
    count = cur.fetchone()[0]
    conn.close()
    assert count == 2


def test_sqlite_dubblett(tmp_path):
    """Kontrollerar att spara_till_sqlite inte skapar dubbletter."""
    db_path = tmp_path / "test_väder.db"
    test_df = pd.DataFrame({
        "datetime": ["2025-08-28 12:00"],
        "date": ["2025-08-28"],
        "time": ["12:00"],
        "temp": [20.5]
    })
    
    # Första insättningen
    kunskapskontroll_1.spara_till_sqlite(test_df, db_path=str(db_path))
    # Andra insättningen (ska ej skapa dubbletter)
    kunskapskontroll_1.spara_till_sqlite(test_df, db_path=str(db_path))
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM temp_per_timme")
    count = cur.fetchone()[0]
    conn.close()
    assert count == 1
