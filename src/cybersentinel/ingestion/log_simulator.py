from __future__ import annotations

import random
import time
from datetime import datetime, timezone
from typing import Iterator

from faker import Faker

from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)

_fake = Faker()

# Répartition basée sur CICIDS2017
_ATTACK_LABELS = [
    ("BENIGN", 0.72),
    ("DoS Hulk", 0.08),
    ("PortScan", 0.07),
    ("DDoS", 0.05),
    ("DoS GoldenEye", 0.03),
    ("FTP-Patator", 0.02),
    ("SSH-Patator", 0.01),
    ("DoS slowloris", 0.01),
    ("DoS Slowhttptest", 0.005),
    ("Bot", 0.005),
]
_LABELS, _WEIGHTS = zip(*_ATTACK_LABELS)

_PROTOCOLS = ["TCP", "UDP", "ICMP"]
_PORTS_COMMON = [80, 443, 22, 21, 25, 53, 3306, 8080, 8443]


def _random_label() -> str:
    return random.choices(_LABELS, weights=_WEIGHTS, k=1)[0]


def _random_ip() -> str:
    return _fake.ipv4_private()


def generate_log_event() -> dict:
    """Génère un seul événement réseau simulé au format CICIDS2017."""
    proto = random.choice(_PROTOCOLS)
    label = _random_label()
    flow_duration = random.randint(0, 120_000_000)  # microseconds

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "src_ip": _random_ip(),
        "dst_ip": _random_ip(),
        "src_port": random.randint(1024, 65535),
        "dst_port": random.choice(_PORTS_COMMON),
        "protocol": proto,
        "flow_duration": flow_duration,
        "total_fwd_packets": random.randint(1, 500),
        "total_bwd_packets": random.randint(1, 300),
        "total_length_fwd_packets": random.randint(0, 100000),
        "total_length_bwd_packets": random.randint(0, 80000),
        "fwd_packet_length_max": random.randint(0, 1500),
        "fwd_packet_length_min": random.randint(0, 100),
        "fwd_packet_length_mean": round(random.uniform(0, 1000), 4),
        "bwd_packet_length_max": random.randint(0, 1500),
        "flow_bytes_per_s": round(random.uniform(0, 1_000_000), 4),
        "flow_packets_per_s": round(random.uniform(0, 10_000), 4),
        "flow_iat_mean": round(random.uniform(0, 100_000), 4),
        "syn_flag_count": random.randint(0, 10),
        "ack_flag_count": random.randint(0, 100),
        "fin_flag_count": random.randint(0, 5),
        "rst_flag_count": random.randint(0, 3),
        "label": label,
        "is_attack": label != "BENIGN",
    }


class LogSimulator:
    """Émet des logs réseau en continu ou par batch."""

    def __init__(self, interval_seconds: float = 1.0, batch_size: int = 100) -> None:
        self._interval = interval_seconds
        self._batch_size = batch_size

    def generate_batch(self, size: int | None = None) -> list[dict]:
        n = size or self._batch_size
        return [generate_log_event() for _ in range(n)]

    def stream(self, max_events: int | None = None) -> Iterator[dict]:
        """Génère un flux continu d'événements, un par seconde."""
        count = 0
        while max_events is None or count < max_events:
            event = generate_log_event()
            logger.debug("Log simulé : %s → %s [%s]", event["src_ip"], event["dst_ip"], event["label"])
            yield event
            count += 1
            time.sleep(self._interval)
