from typing import Optional
from datetime import datetime


class ContactIntegrationItem:
    def __init__(
        self,
        id: Optional[str] = None,
        createdAt: Optional[datetime] = None,
        updatedAt: Optional[datetime] = None,
        archived: Optional[bool] = False,
        firstName: Optional[str] = None,
        lastName: Optional[str] = None,
        email: Optional[str] = None,
    ):
        self.id = id
        self.createdAt = createdAt
        self.updatedAt = updatedAt
        self.archived = archived
        self.firstName = firstName
        self.lastName = lastName
        self.email = email

    def __str__(self) -> str:
        return (
            f"First name: {self.firstName} | "
            f"Last name: {self.lastName} | "
            f"Email ID: {self.email}"
        )
    
    def to_dict(self) -> dict:
        """Convert the contact item to a dictionary for JSON serialization"""
        return {
            'id': self.id,
            'createdAt': self.createdAt,
            'updatedAt': self.updatedAt,
            'archived': self.archived,
            'firstName': self.firstName,
            'lastName': self.lastName,
            'email': self.email,
        }