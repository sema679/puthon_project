from pydantic import BaseModel, EmailStr, Field, validator, ConfigDict
from typing import Optional, List
from datetime import datetime


# ========== User Schemas ==========
class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, description="Имя пользователя")
    email: EmailStr = Field(..., description="Email адрес")


class UserCreate(UserBase):
    password: str = Field(..., min_length=6, max_length=100, description="Пароль")


class UserLogin(BaseModel):
    username: str = Field(..., description="Имя пользователя")
    password: str = Field(..., description="Пароль")


class UserResponse(UserBase):
    id: int
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ========== Movie Schemas ==========
class MovieBase(BaseModel):
    title: str = Field(..., max_length=200, description="Название фильма")
    description: Optional[str] = Field(None, description="Описание фильма")
    genre: str = Field(..., max_length=50, description="Жанр")
    year: int = Field(..., ge=1900, le=2100, description="Год выпуска")
    budget: Optional[int] = Field(None, ge=0, description="Бюджет в долларах")
    is_oscar_winner: bool = Field(False, description="Получал ли Оскар")


class MovieCreate(MovieBase):
    pass


class MovieUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    description: Optional[str] = None
    genre: Optional[str] = Field(None, max_length=50)
    year: Optional[int] = Field(None, ge=1900, le=2100)
    budget: Optional[int] = Field(None, ge=0)
    is_oscar_winner: Optional[bool] = None


class MovieResponse(MovieBase):
    id: int
    rating: float = Field(..., ge=0, le=10, description="Средний рейтинг")
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ========== Review Schemas ==========
class ReviewBase(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000, description="Текст отзыва")
    rating: int = Field(..., ge=1, le=5, description="Оценка от 1 до 5")


class ReviewCreate(ReviewBase):
    movie_id: int = Field(..., description="ID фильма")


class ReviewResponse(ReviewBase):
    id: int
    movie_id: int
    user_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ========== Token Schemas ==========
class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    username: Optional[str] = None


# ========== Watched Movie Schemas ==========
class WatchedMovieBase(BaseModel):
    movie_id: int = Field(..., description="ID фильма")
    user_rating: Optional[int] = Field(None, ge=1, le=5, description="Оценка пользователя")


class WatchedMovieCreate(WatchedMovieBase):
    pass


class WatchedMovieResponse(WatchedMovieBase):
    id: int
    user_id: int
    watched_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ========== Search Schemas ==========
class MovieSearch(BaseModel):
    title: Optional[str] = None
    genre: Optional[str] = None
    year: Optional[int] = None
    min_rating: Optional[float] = Field(None, ge=0, le=10)
    is_oscar_winner: Optional[bool] = None


# ========== Pagination Schemas ==========
class PaginationParams(BaseModel):
    skip: int = Field(0, ge=0, description="Количество записей для пропуска")
    limit: int = Field(100, ge=1, le=1000, description="Количество записей на странице")
