from fastapi import APIRouter

from invoice_agent.api.dependencies import DocumentServiceDep
from invoice_agent.api.schemas import PriceChangeOut

router = APIRouter(prefix="/prices", tags=["prices"])


@router.get("/changes")
async def list_price_changes(service: DocumentServiceDep) -> list[PriceChangeOut]:
    return [PriceChangeOut.from_change(change) for change in await service.price_changes()]
