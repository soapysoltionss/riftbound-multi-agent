"""Simple script to ingest a CSV of cards into Qdrant.

This is a small demo: it will connect to Qdrant if available and create a collection
based on `config/qdrant_config.json`. It uses placeholder vector embeddings (zero vectors)
— replace with your embedding function for production.
"""
import json
import os
import argparse


def load_config():
    with open("config/qdrant_config.json", "r", encoding="utf-8") as f:
        return json.load(f)


def ingest(csv_path: str, allow_fail: bool = False):
    cfg = load_config()
    try:
        from qdrant_client import QdrantClient, models
    except Exception:
        msg = "qdrant-client not installed or unavailable; skipping ingestion."
        if allow_fail:
            print(msg)
            return
        raise RuntimeError(msg)

    client = QdrantClient(host=os.environ.get("QDRANT_HOST", "localhost"), port=int(os.environ.get("QDRANT_PORT", 6333)))
    collection = cfg.get("collection_name", "riftbound_cards")
    # Create collection (recreate for demo)
    try:
        client.recreate_collection(collection_name=collection, vectors_config=models.VectorsConfig(size=cfg.get("vector_size", 1536), distance=cfg.get("distance", "Cos")))
    except Exception:
        pass

    # Read CSV and upsert points with placeholder vectors
    import csv

    points = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            point = models.PointStruct(id=i, vector=[0.0] * cfg.get("vector_size", 1536), payload=row)
            points.append(point)
    # Upsert in batches
    client.upsert(collection_name=collection, points=points)
    print(f"Ingested {len(points)} points into {collection}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", nargs="?", default="data/cards_sample.csv")
    parser.add_argument("--allow-fail", action="store_true", help="Do not raise if qdrant-client is missing")
    args = parser.parse_args()
    ingest(args.csv, allow_fail=args.allow_fail)


if __name__ == "__main__":
    main()
