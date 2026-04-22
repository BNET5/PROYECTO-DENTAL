from fastapi import FastAPI, Depends, HTTPException, Security
from fastapi.middleware.cors import CORSMiddleware
from backend.api.v1.router import api_v1_router
from backend.api.fhir.router import fhir_router
from backend.api.dicom.router import dicom_router
from backend.core.config import settings
from backend.core.security import get_current_user

app = FastAPI(
    title="Sistema Dental Niño Jesús - API Inteligente",
    description="API de gestión odontológica con soporte FHIR R5, DICOMweb e IA",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# Configuración de CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(api_v1_router, prefix="/api/v1", tags=["REST API Core"])
app.include_router(fhir_router, prefix="/fhir/r5", tags=["FHIR R5 Interoperability"])
app.include_router(dicom_router, prefix="/dicomweb", tags=["DICOMweb Imaging"])

@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "version": "1.0.0",
        "compliance": ["FHIR R5", "DICOM PS3.17", "ISO 27001"]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
