from src import database
from src.collectors.google_trends import GoogleTrendsRSSProvider


def main():
    provider = GoogleTrendsRSSProvider()
    database.initialize_database()

    observations = provider.collect("US")

    saved = 0

    for observation in observations:
        database.add_market_observation(observation)
        saved += 1

    print(f"Collected {len(observations)} trends.")
    print(f"Saved {saved} observations to the database.")


if __name__ == "__main__":
    main()
