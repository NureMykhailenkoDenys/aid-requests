"""HTTP-маршрути (docs/api-contract.md)."""
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.services import RequestService

router = APIRouter()


def get_service(request: Request) -> RequestService:
    return request.app.state.service


Service = Annotated[RequestService, Depends(get_service)]


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/volunteers")
def list_volunteers(service: Service):
    return service.list_volunteers()
