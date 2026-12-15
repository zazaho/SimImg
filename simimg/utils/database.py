"""Persistent cache of image hash values per file hash and hashing method"""
import os
import sqlite3

# bump when the table layout changes: older databases are then emptied
_SCHEMA_VERSION = 2
# stay below the limit on the number of variables in one SQLite statement
_CHUNK_SIZE = 500


def create_connection(db_file):
    "Create a connection to the DataBase"

    dir_name = os.path.dirname(db_file)
    if not os.path.isdir(dir_name):
        try:
            os.mkdir(dir_name)
        except OSError:
            return None

    try:
        db_connection = sqlite3.connect(db_file)
        return db_connection
    except sqlite3.Error:
        return None


def create_tables(db_connection, clear=None):
    "Create or empty the required tables in the DataBase"

    sql_create_table = (
        "CREATE TABLE IF NOT EXISTS hash_value "
        "("
        "file_hash TEXT NOT NULL,"
        "method TEXT NOT NULL,"
        "value BLOB NOT NULL,"
        "PRIMARY KEY (file_hash, method)"
        ") WITHOUT ROWID"
    )

    try:
        version = db_connection.execute("PRAGMA user_version").fetchone()[0]
        if clear or version != _SCHEMA_VERSION:
            db_connection.execute("DROP TABLE IF EXISTS HashValueTable")
            db_connection.execute("DROP TABLE IF EXISTS hash_value")
            db_connection.execute("VACUUM")
        db_connection.execute(sql_create_table)
        db_connection.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")
        db_connection.commit()
        return True
    except sqlite3.Error:
        return False


def close_connection(db_connection):
    try:
        db_connection.commit()
        db_connection.close()
    except sqlite3.Error:
        return


def get_hashes(checksums, method, db_connection=None):
    "Return a dict checksum: hash value (list of bytes) for the checksums that are stored"
    checksums = list(checksums)
    found = {}
    try:
        for start in range(0, len(checksums), _CHUNK_SIZE):
            chunk = checksums[start:start + _CHUNK_SIZE]
            placeholders = ",".join("?" * len(chunk))
            rows = db_connection.execute(
                "SELECT file_hash, value FROM hash_value "
                f"WHERE method=? AND file_hash IN ({placeholders})",
                [method, *chunk]
            )
            found.update((file_hash, list(value)) for file_hash, value in rows)
    except sqlite3.Error:
        pass
    return found


def set_hashes(checksum_hash_tuples, method, db_connection=None):
    "Store (checksum, hash value as list of bytes) pairs"

    if not checksum_hash_tuples:
        return

    db_connection.executemany(
        "INSERT OR REPLACE INTO hash_value (file_hash, method, value) VALUES(?, ?, ?)",
        [(checksum, method, bytes(value)) for checksum, value in checksum_hash_tuples]
    )
    db_connection.commit()
