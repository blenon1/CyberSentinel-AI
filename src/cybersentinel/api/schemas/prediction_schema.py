from __future__ import annotations

from pydantic import BaseModel, Field


class NetworkFeatures(BaseModel):
    """Features réseau d'un flux à analyser — format CICIDS2017 normalisé."""

    flow_duration: float = Field(..., ge=0, description="Durée du flux en microsecondes")
    total_fwd_packets: int = Field(..., ge=0)
    total_bwd_packets: int = Field(..., ge=0)
    total_length_fwd_packets: float = Field(..., ge=0)
    total_length_bwd_packets: float = Field(..., ge=0)
    fwd_packet_length_max: float = Field(..., ge=0)
    fwd_packet_length_min: float = Field(..., ge=0)
    fwd_packet_length_mean: float = Field(..., ge=0)
    bwd_packet_length_max: float = Field(..., ge=0)
    flow_bytes_per_s: float = Field(..., ge=0)
    flow_packets_per_s: float = Field(..., ge=0)
    flow_iat_mean: float = Field(..., ge=0)
    syn_flag_count: int = Field(..., ge=0)
    ack_flag_count: int = Field(..., ge=0)
    fin_flag_count: int = Field(..., ge=0)
    rst_flag_count: int = Field(..., ge=0)

    model_config = {
        "json_schema_extra": {
            "example": {
                "flow_duration": 12345,
                "total_fwd_packets": 10,
                "total_bwd_packets": 8,
                "total_length_fwd_packets": 1500.0,
                "total_length_bwd_packets": 900.0,
                "fwd_packet_length_max": 200.0,
                "fwd_packet_length_min": 40.0,
                "fwd_packet_length_mean": 150.0,
                "bwd_packet_length_max": 180.0,
                "flow_bytes_per_s": 12000.0,
                "flow_packets_per_s": 50.0,
                "flow_iat_mean": 250.0,
                "syn_flag_count": 1,
                "ack_flag_count": 8,
                "fin_flag_count": 1,
                "rst_flag_count": 0,
            }
        }
    }
