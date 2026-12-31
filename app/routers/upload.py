from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_active_user, get_owned_dataset
from app.core.exceptions import FileTooLargeError, InvalidFileError
from app.database import get_db
from app.models import Dataset, User
from app.schemas import DatasetList, DatasetListItem, DatasetResponse
from app.services.file_service import (
    generate_unique_filename,
    process_csv,
    save_file,
    validate_file,
)

router = APIRouter(prefix="/api/v1/datasets", tags=["Datasets"])


@router.post(
    "/upload", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED
)
async def upload(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> Dataset:
    try:
        validate_file(file)
        filename = generate_unique_filename(file.filename)
        file_size = await save_file(file, filename)
    except InvalidFileError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except FileTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,  
            detail=str(exc),
        ) from exc
    dataset = Dataset(
        user_id=current_user.id,
        filename=filename,
        original_filename=file.filename,
        file_size=file_size,
    )

    db.add(dataset)
    await db.flush()
    process_csv(dataset)
    await db.flush()
    await db.refresh(dataset)
    return dataset


@router.get("", response_model=DatasetList)
async def dataset_list(
    limit: int = Query(default=20, gt=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> DatasetList:

    total_result = await db.execute(
        select(func.count())
        .select_from(Dataset)
        .where(Dataset.user_id == current_user.id)
    )
    total = total_result.scalar_one()

    result = await db.execute(
        select(Dataset)
        .where(Dataset.user_id == current_user.id)
        .order_by(Dataset.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    datasets = result.scalars().all()

    items = [DatasetListItem.model_validate(dataset) for dataset in datasets]
    return DatasetList(
        total=total,
        limit=limit,
        offset=offset,
        has_more=(offset + len(items)) < total,
        items=items,
    )


@router.get("/{dataset_id}", response_model=DatasetResponse)
async def get_dataset(
    dataset: Dataset = Depends(get_owned_dataset),
) -> Dataset:
    return dataset
