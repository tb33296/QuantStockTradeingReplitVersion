"""
Charges Calculation Engine.
Computes brokerage, STT, exchange charges, GST, SEBI, and stamp duty.
"""

from dataclasses import dataclass

from config.config import (
    BROKERAGE_PER_ORDER,
    STT_INTRADAY_PCT,
    EXCHANGE_TXN_PCT,
    GST_PCT,
    SEBI_CHARGES_PER_CRORE,
    STAMP_DUTY_PCT,
)
from utils.helpers import round2


@dataclass
class ChargeBreakdown:
    brokerage: float
    stt: float
    exchange_charges: float
    gst: float
    sebi_charges: float
    stamp_duty: float

    @property
    def total(self) -> float:
        return round2(
            self.brokerage + self.stt + self.exchange_charges
            + self.gst + self.sebi_charges + self.stamp_duty
        )

    def to_dict(self) -> dict:
        return {
            "brokerage": self.brokerage,
            "stt": self.stt,
            "exchange_charges": self.exchange_charges,
            "gst": self.gst,
            "sebi_charges": self.sebi_charges,
            "stamp_duty": self.stamp_duty,
            "total": self.total,
        }


class ChargesEngine:
    """Calculates all Indian equity intraday transaction charges."""

    def compute(
        self,
        entry_price: float,
        exit_price: float,
        quantity: int,
        direction: str,
    ) -> ChargeBreakdown:
        """
        Compute charges for a completed intraday trade.
        direction: 'BUY' or 'SELL'
        """
        buy_value = entry_price * quantity if direction == "BUY" else exit_price * quantity
        sell_value = exit_price * quantity if direction == "BUY" else entry_price * quantity
        turnover = buy_value + sell_value

        brokerage = round2(BROKERAGE_PER_ORDER * 2)

        stt = round2(sell_value * STT_INTRADAY_PCT / 100)

        exchange_charges = round2(turnover * EXCHANGE_TXN_PCT / 100)

        gst = round2((brokerage + exchange_charges) * GST_PCT / 100)

        sebi_charges = round2(turnover / 1_00_00_000 * SEBI_CHARGES_PER_CRORE)

        stamp_duty = round2(buy_value * STAMP_DUTY_PCT / 100)

        return ChargeBreakdown(
            brokerage=brokerage,
            stt=stt,
            exchange_charges=exchange_charges,
            gst=gst,
            sebi_charges=sebi_charges,
            stamp_duty=stamp_duty,
        )
