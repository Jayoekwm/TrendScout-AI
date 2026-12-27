from src.collectors.google_trends import GoogleTrendsRSSProvider
from src.database import add_market_observation, initialize_database


def main():
    provider = GoogleTrendsRSSProvider()

    initialize_database()

    observations = provider.collect("US")

    saved = 0

    for observation in observations:
        add_market_observation(observation)
        saved += 1

    print(f"Collected {len(observations)} observations.")
    print(f"Saved {saved} observations to the database.")


if __name__ == "__main__":
    main()
