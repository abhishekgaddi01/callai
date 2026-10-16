from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.user import User
from backend.app.models.contact import Contact
from backend.app.schemas.contact import ContactCreate, ContactUpdate, ContactResponse

router = APIRouter()

@router.get("", response_model=List[ContactResponse])
async def list_contacts(
    search: Optional[str] = Query(None, description="Search by name or phone"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(Contact).where(Contact.user_id == current_user.id)
    if search:
        search_pattern = f"%{search}%"
        query = query.where(
            or_(
                Contact.name.ilike(search_pattern),
                Contact.phone.ilike(search_pattern)
            )
        )
    query = query.order_by(Contact.name.asc())
    res = await db.execute(query)
    return res.scalars().all()

@router.post("", response_model=ContactResponse, status_code=status.HTTP_201_CREATED)
async def create_contact(
    contact_in: ContactCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    contact = Contact(
        user_id=current_user.id,
        name=contact_in.name,
        phone=contact_in.phone,
        email=contact_in.email,
        relationship_type=contact_in.relationship_type,
        notes=contact_in.notes
    )
    db.add(contact)
    await db.commit()
    await db.refresh(contact)
    return contact

@router.get("/{contact_id}", response_model=ContactResponse)
async def get_contact(
    contact_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(
        select(Contact).where(Contact.id == contact_id, Contact.user_id == current_user.id)
    )
    contact = res.scalars().first()
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")
    return contact

@router.put("/{contact_id}", response_model=ContactResponse)
async def update_contact(
    contact_id: int,
    contact_in: ContactUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(
        select(Contact).where(Contact.id == contact_id, Contact.user_id == current_user.id)
    )
    contact = res.scalars().first()
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")
        
    if contact_in.name is not None:
        contact.name = contact_in.name
    if contact_in.phone is not None:
        contact.phone = contact_in.phone
    if contact_in.email is not None:
        contact.email = contact_in.email
    if contact_in.relationship_type is not None:
        contact.relationship_type = contact_in.relationship_type
    if contact_in.notes is not None:
        contact.notes = contact_in.notes
        
    await db.commit()
    await db.refresh(contact)
    return contact

@router.delete("/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contact(
    contact_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(
        select(Contact).where(Contact.id == contact_id, Contact.user_id == current_user.id)
    )
    contact = res.scalars().first()
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")
        
    await db.delete(contact)
    await db.commit()
    return None
