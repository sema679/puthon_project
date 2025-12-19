from sqlalchemy import Boolean, Column, Integer, String, Float, Text, DateTime, ForeignKey, CheckConstraint
from sqlalchemy.orm import relationship
from datetime import datetime
from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    reviews = relationship("Review", back_populates="user", cascade="all, delete-orphan")
    login_history = relationship("LoginHistory", back_populates="user", cascade="all, delete-orphan")
    watched_movies = relationship("WatchedMovie", back_populates="user", cascade="all, delete-orphan")


class Movie(Base):
    __tablename__ = "movies"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False, index=True)
    description = Column(Text)
    genre = Column(String(50))
    year = Column(Integer)
    rating = Column(Float, default=0.0)
    budget = Column(Integer)
    is_oscar_winner = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Constraints
    __table_args__ = (
        CheckConstraint('year >= 1900 AND year <= 2100', name='check_year'),
        CheckConstraint('rating >= 0 AND rating <= 10', name='check_rating'),
    )

    # Relationships
    reviews = relationship("Review", back_populates="movie", cascade="all, delete-orphan")
    watched_by = relationship("WatchedMovie", back_populates="movie", cascade="all, delete-orphan")


class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, index=True)
    text = Column(Text, nullable=False)
    rating = Column(Integer, nullable=False)
    movie_id = Column(Integer, ForeignKey("movies.id", ondelete="CASCADE"))
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    created_at = Column(DateTime, default=datetime.utcnow)

    # Constraints
    __table_args__ = (
        CheckConstraint('rating >= 1 AND rating <= 5', name='check_rating_range'),
    )

    # Relationships
    movie = relationship("Movie", back_populates="reviews")
    user = relationship("User", back_populates="reviews")


class LoginHistory(Base):
    __tablename__ = "login_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    login_type = Column(String(20))
    ip_address = Column(String(45))
    user_agent = Column(Text)
    timestamp = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="login_history")


class WatchedMovie(Base):
    __tablename__ = "watched_movies"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    movie_id = Column(Integer, ForeignKey("movies.id", ondelete="CASCADE"))
    watched_at = Column(DateTime, default=datetime.utcnow)
    user_rating = Column(Integer)

    # Constraints
    __table_args__ = (
        CheckConstraint('user_rating >= 1 AND user_rating <= 5', name='check_user_rating'),
    )

    # Relationships
    user = relationship("User", back_populates="watched_movies")
    movie = relationship("Movie", back_populates="watched_by")

    # Unique constraint чтобы пользователь не мог добавить один фильм несколько раз
    __table_args__ += (CheckConstraint('user_rating >= 1 AND user_rating <= 5', name='check_user_rating'),)
