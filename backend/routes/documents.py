from fastapi import APIRouter, File, HTTPException, UploadFile

from backend.models.record import DocumentContent, DocumentEditRequest
from backend.services.knowledge_base import SUPPORTED_EXTENSIONS, knowledge_base

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("")
def list_documents():
    return {"documents": knowledge_base.documents()}


@router.get("/{file_name}", response_model=DocumentContent)
def get_document(file_name: str):
    try:
        return DocumentContent(file_name=file_name, content=knowledge_base.get_document_text(file_name))
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.put("/{file_name}")
def edit_document(file_name: str, request: DocumentEditRequest):
    try:
        return knowledge_base.update_document(file_name, request.content)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        knowledge_base.record_failure("invalid_document")
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.delete("/{file_name}", status_code=204)
def delete_document(file_name: str):
    try:
        knowledge_base.delete_document(file_name)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post("/upload", status_code=201)
async def upload_document(file: UploadFile = File(...)):
    file_name = file.filename or "untitled.txt"
    if not any(file_name.lower().endswith(extension) for extension in SUPPORTED_EXTENSIONS):
        knowledge_base.record_failure("unsupported_file")
        raise HTTPException(status_code=422, detail="Only .txt and .md documents are supported.")
    try:
        content = (await file.read()).decode("utf-8")
        return knowledge_base.index_document(file_name, content)
    except UnicodeDecodeError as error:
        knowledge_base.record_failure("corrupted_file")
        raise HTTPException(status_code=422, detail="The document must be valid UTF-8 text.") from error
    except ValueError as error:
        knowledge_base.record_failure("invalid_document")
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/reindex-samples")
def reindex_samples():
    return {"results": knowledge_base.index_sample_documents()}