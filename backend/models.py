"""
models.py - Database Models for Favor Trader
============================================

This module defines the data structures for tracking:
- Users: Community members who offer and request favors
- Favors: Things people can do or need done
- Matches: AI-suggested pairings between offers and requests

WHY SQLALCHEMY?
SQLAlchemy is Python's most popular ORM (Object-Relational Mapper).
It lets us write Python classes instead of raw SQL, making the code
readable and database-agnostic (swap SQLite for PostgreSQL later).

TEACHING POINT: Each class below becomes a database table.
Each attribute becomes a column. The relationships connect tables.
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
import enum

# Base class all models inherit from - SQLAlchemy magic
Base = declarative_base()


class FavorType(enum.Enum):
    """
    Favors are either OFFERS (I can do this) or REQUESTS (I need this).
    
    Using an enum ensures data consistency - you can't accidentally
    store "offfer" with a typo. The database enforces valid values.
    """
    OFFER = "offer"      # "I can fix bikes"
    REQUEST = "request"  # "I need help moving"


class FavorStatus(enum.Enum):
    """
    Lifecycle of a favor:
    
    ACTIVE → Someone posts it, visible to matchers
    MATCHED → AI found a potential partner, awaiting confirmation
    COMPLETED → Both parties confirmed the exchange happened
    CANCELLED → Poster withdrew the favor
    """
    ACTIVE = "active"
    MATCHED = "matched"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class User(Base):
    """
    Community members who participate in favor exchanges.
    
    DESIGN DECISION: Minimal required fields for demo.
    In production, you'd add: email verification, profile photos,
    reputation scores, skill tags, location data, etc.
    
    The `favors` relationship lets you do: user.favors to get
    all favors posted by this user (SQLAlchemy handles the JOIN).
    """
    __tablename__ = "users"
    
    # Primary key - auto-incrementing unique identifier
    id = Column(Integer, primary_key=True, index=True)
    
    # Display name in the community
    name = Column(String(100), nullable=False)
    
    # Brief self-description: skills, interests, what you're about
    bio = Column(Text, default="")
    
    # When they joined - useful for trust signals
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # One user can have many favors (one-to-many relationship)
    # back_populates creates bidirectional link: favor.user works too
    favors = relationship("Favor", back_populates="user")


class Favor(Base):
    """
    The core unit of exchange - something someone can do or needs done.
    
    TEACHING POINT: This is where Claude's AI matching happens.
    The `description` field is what Claude reads to understand
    what someone offers/needs and find compatible matches.
    
    Good descriptions lead to better matches:
    ❌ "help with stuff"
    ✅ "Can teach Python basics, 1-2 hours, weekday evenings"
    """
    __tablename__ = "favors"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign key links this favor to a specific user
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # OFFER or REQUEST - determines matching logic
    favor_type = Column(Enum(FavorType), nullable=False)
    
    # Short title for listings: "Bike repair", "Python tutoring"
    title = Column(String(200), nullable=False)
    
    # Detailed description - THIS IS WHAT CLAUDE READS
    # Include: what exactly, time commitment, any requirements
    description = Column(Text, nullable=False)
    
    # Optional: categorize favors for filtering
    # Examples: "tech", "physical", "creative", "education"
    category = Column(String(50), default="general")
    
    # Current lifecycle state
    status = Column(Enum(FavorStatus), default=FavorStatus.ACTIVE)
    
    # Timestamps for tracking and sorting
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Bidirectional relationship to User
    user = relationship("User", back_populates="favors")
    
    # A favor can be in multiple matches (as either side)
    matches_as_offer = relationship(
        "Match", 
        back_populates="offer",
        foreign_keys="Match.offer_id"
    )
    matches_as_request = relationship(
        "Match", 
        back_populates="request",
        foreign_keys="Match.request_id"
    )


class Match(Base):
    """
    AI-suggested pairing between an OFFER and a REQUEST.
    
    HOW MATCHING WORKS:
    1. User posts a new favor (offer or request)
    2. System sends ALL active favors to Claude
    3. Claude analyzes compatibility and suggests matches
    4. Matches are stored here with AI's reasoning
    5. Users can accept/reject suggested matches
    
    The `ai_reasoning` field stores Claude's explanation of WHY
    these two favors are compatible - transparency for users.
    """
    __tablename__ = "matches"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # The two favors being matched
    offer_id = Column(Integer, ForeignKey("favors.id"), nullable=False)
    request_id = Column(Integer, ForeignKey("favors.id"), nullable=False)
    
    # Claude's confidence score (0.0 to 1.0)
    # Higher = more confident this is a good match
    confidence_score = Column(Integer, default=0)  # Stored as 0-100
    
    # Claude's explanation of why these match
    # Example: "Both involve Python programming. The offer to teach
    # basics aligns with the request for help learning to code."
    ai_reasoning = Column(Text, default="")
    
    # Has the offer-poster accepted this match?
    offer_accepted = Column(Boolean, default=False)
    
    # Has the request-poster accepted this match?
    request_accepted = Column(Boolean, default=False)
    
    # When both accept, this becomes True
    is_confirmed = Column(Boolean, default=False)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships for easy access
    offer = relationship("Favor", foreign_keys=[offer_id], back_populates="matches_as_offer")
    request = relationship("Favor", foreign_keys=[request_id], back_populates="matches_as_request")
