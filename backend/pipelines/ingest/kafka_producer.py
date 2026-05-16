"""Simulated Kafka producer — replays M5 sales data as a streaming feed."""

from core.config import settings


def simulate_sales_stream(batch_size: int = 100) -> None:
    """Publish batches of simulated sales transactions to Kafka.

    Each message: {"item_id": str, "store_id": str, "date": str, "sales": int}
    """
    # TODO: from kafka import KafkaProducer
    # TODO: producer = KafkaProducer(bootstrap_servers=settings.kafka_bootstrap_servers)
    # TODO: read rows from data/processed/m5_sales.parquet via DuckDB
    # TODO: publish each row as JSON to settings.kafka_topic_sales
    print(f"[kafka_producer] Streaming to {settings.kafka_topic_sales}")


if __name__ == "__main__":
    simulate_sales_stream()
