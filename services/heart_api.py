from __future__ import annotations



from dataclasses import dataclass
from typing import Optional

import requests


HEART_API_URL = "http://marcconrad.com/uob/heart/api.php"


@dataclass
class HeartPuzzleData:
    """
    Pure data representation of a Heart Game puzzle.

    UI code can turn image_bytes into a pygame.Surface when needed.
    """

    image_bytes: bytes
    image_url: str
    solution: int
    carrots: int


class HeartGameClient:
    """
    Client for the Heart Game API. 

    This module is intentionally independent from pygame to keep
    the service layer decoupled from the UI layer.
    """

    def __init__(
        self,
        base_url: str = HEART_API_URL,
        session: Optional[requests.Session] = None,
        timeout: float = 10.0,
    ) -> None:
        self.base_url = base_url
        self._session = session or requests.Session()
        self.timeout = timeout

    def fetch_puzzle(self) -> HeartPuzzleData:
        """
        Fetch a new puzzle from the Heart Game API.(LOW COUPLING)
        """
        meta_resp = self._session.get(self.base_url, timeout=self.timeout)
        meta_resp.raise_for_status()
        data = meta_resp.json()

        image_url = data["question"]
        solution = int(data["solution"])
        carrots = int(data.get("carrots", 0))

        img_resp = self._session.get(image_url, timeout=self.timeout)
        img_resp.raise_for_status()

        return HeartPuzzleData(
            image_bytes=img_resp.content,
            image_url=image_url,
            solution=solution,
            carrots=carrots,
        )

