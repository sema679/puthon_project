from sqlalchemy.orm import Session
from sqlalchemy import func, desc, or_
from typing import List, Optional, Dict, Any
from datetime import datetime

import models
import schemas


# ========== User CRUD ==========
def create_user(db: Session, user: schemas.UserCreate) -> models.User:
    """Создание нового пользователя"""
    from auth import get_password_hash

    db_user = models.User(
        username=user.username,
        email=user.email,
        hashed_password=get_password_hash(user.password)
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def get_user(db: Session, user_id: int) -> Optional[models.User]:
    """Получение пользователя по ID"""
    return db.query(models.User).filter(models.User.id == user_id).first()


def get_user_by_username(db: Session, username: str) -> Optional[models.User]:
    """Получение пользователя по имени"""
    return db.query(models.User).filter(models.User.username == username).first()


def get_user_by_email(db: Session, email: str) -> Optional[models.User]:
    """Получение пользователя по email"""
    return db.query(models.User).filter(models.User.email == email).first()


def get_users(db: Session, skip: int = 0, limit: int = 100) -> List[models.User]:
    """Получение списка пользователей с пагинацией"""
    return db.query(models.User).offset(skip).limit(limit).all()


# ========== Movie CRUD ==========
def create_movie(db: Session, movie: schemas.MovieCreate) -> models.Movie:
    """Создание нового фильма"""
    db_movie = models.Movie(**movie.model_dump())
    db.add(db_movie)
    db.commit()
    db.refresh(db_movie)
    return db_movie


def get_movie(db: Session, movie_id: int) -> Optional[models.Movie]:
    """Получение фильма по ID"""
    return db.query(models.Movie).filter(models.Movie.id == movie_id).first()


def get_movies(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    search_params: Optional[Dict[str, Any]] = None
) -> List[models.Movie]:
    """Получение фильмов с фильтрацией"""
    query = db.query(models.Movie)

    if search_params:
        if search_params.get("title"):
            query = query.filter(models.Movie.title.ilike(f"%{search_params['title']}%"))
        if search_params.get("genre"):
            query = query.filter(models.Movie.genre.ilike(f"%{search_params['genre']}%"))
        if search_params.get("year"):
            query = query.filter(models.Movie.year == search_params["year"])
        if search_params.get("min_rating"):
            query = query.filter(models.Movie.rating >= search_params["min_rating"])
        if search_params.get("is_oscar_winner") is not None:
            query = query.filter(models.Movie.is_oscar_winner == search_params["is_oscar_winner"])

    return query.order_by(desc(models.Movie.rating)).offset(skip).limit(limit).all()


def update_movie(
    db: Session,
    movie_id: int,
    movie_update: schemas.MovieUpdate
) -> Optional[models.Movie]:
    """Обновление фильма"""
    db_movie = get_movie(db, movie_id)
    if not db_movie:
        return None

    update_data = movie_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_movie, field, value)

    db.commit()
    db.refresh(db_movie)
    return db_movie


def delete_movie(db: Session, movie_id: int) -> bool:
    """Удаление фильма"""
    db_movie = get_movie(db, movie_id)
    if not db_movie:
        return False

    db.delete(db_movie)
    db.commit()
    return True


def count_movies(db: Session) -> int:
    """Подсчет общего количества фильмов"""
    return db.query(models.Movie).count()


# ========== Review CRUD ==========
def create_review(
    db: Session,
    review: schemas.ReviewCreate,
    user_id: int
) -> Optional[models.Review]:
    """Создание отзыва"""
    # Проверяем существование фильма
    movie = get_movie(db, review.movie_id)
    if not movie:
        return None

    # Проверяем, не оставлял ли пользователь уже отзыв на этот фильм
    existing_review = db.query(models.Review).filter(
        models.Review.movie_id == review.movie_id,
        models.Review.user_id == user_id
    ).first()

    if existing_review:
        return None  # Или можно обновить существующий отзыв

    db_review = models.Review(
        **review.model_dump(),
        user_id=user_id
    )
    db.add(db_review)

    # Обновляем средний рейтинг фильма
    update_movie_rating(db, review.movie_id)

    db.commit()
    db.refresh(db_review)
    return db_review


def get_review(db: Session, review_id: int) -> Optional[models.Review]:
    """Получение отзыва по ID"""
    return db.query(models.Review).filter(models.Review.id == review_id).first()


def get_reviews_for_movie(
    db: Session,
    movie_id: int,
    skip: int = 0,
    limit: int = 100
) -> List[models.Review]:
    """Получение отзывов для фильма"""
    return (
        db.query(models.Review)
        .filter(models.Review.movie_id == movie_id)
        .order_by(desc(models.Review.created_at))
        .offset(skip)
        .limit(limit)
        .all()
    )


def get_user_reviews(db: Session, user_id: int) -> List[models.Review]:
    """Получение отзывов пользователя"""
    return db.query(models.Review).filter(models.Review.user_id == user_id).all()


def update_movie_rating(db: Session, movie_id: int) -> None:
    """Обновление среднего рейтинга фильма"""
    reviews = get_reviews_for_movie(db, movie_id, limit=1000)
    if reviews:
        avg_rating = sum([r.rating for r in reviews]) / len(reviews)
        movie = get_movie(db, movie_id)
        if movie:
            movie.rating = round(avg_rating, 1)
            db.commit()


def delete_review(db: Session, review_id: int, user_id: int) -> bool:
    """Удаление отзыва (только владельцем)"""
    review = db.query(models.Review).filter(
        models.Review.id == review_id,
        models.Review.user_id == user_id
    ).first()

    if not review:
        return False

    movie_id = review.movie_id
    db.delete(review)
    db.commit()

    # Обновляем рейтинг фильма после удаления отзыва
    update_movie_rating(db, movie_id)

    return True


# ========== Watched Movie CRUD ==========
def add_watched_movie(
    db: Session,
    user_id: int,
    movie_id: int,
    rating: Optional[int] = None
) -> Optional[models.WatchedMovie]:
    """Добавление фильма в просмотренные"""
    # Проверяем существование фильма
    movie = get_movie(db, movie_id)
    if not movie:
        return None

    # Проверяем, не добавлен ли уже фильм
    existing = db.query(models.WatchedMovie).filter(
        models.WatchedMovie.user_id == user_id,
        models.WatchedMovie.movie_id == movie_id
    ).first()

    if existing:
        # Обновляем существующую запись
        if rating is not None:
            existing.user_rating = rating
            existing.watched_at = datetime.utcnow()
        db.commit()
        db.refresh(existing)
        return existing

    watched_movie = models.WatchedMovie(
        user_id=user_id,
        movie_id=movie_id,
        user_rating=rating
    )
    db.add(watched_movie)
    db.commit()
    db.refresh(watched_movie)
    return watched_movie


def get_watched_movies(db: Session, user_id: int) -> List[models.WatchedMovie]:
    """Получение просмотренных фильмов пользователя"""
    return (
        db.query(models.WatchedMovie)
        .filter(models.WatchedMovie.user_id == user_id)
        .order_by(desc(models.WatchedMovie.watched_at))
        .all()
    )


def remove_watched_movie(db: Session, user_id: int, movie_id: int) -> bool:
    """Удаление фильма из просмотренных"""
    watched = db.query(models.WatchedMovie).filter(
        models.WatchedMovie.user_id == user_id,
        models.WatchedMovie.movie_id == movie_id
    ).first()

    if not watched:
        return False

    db.delete(watched)
    db.commit()
    return True


# ========== Login History CRUD ==========
def add_login_history(
    db: Session,
    user_id: int,
    login_type: str,
    ip_address: str,
    user_agent: str
) -> models.LoginHistory:
    """Добавление записи в историю входов"""
    history = models.LoginHistory(
        user_id=user_id,
        login_type=login_type,
        ip_address=ip_address,
        user_agent=user_agent
    )
    db.add(history)
    db.commit()
    db.refresh(history)
    return history


def get_user_login_history(
    db: Session,
    user_id: int,
    limit: int = 10
) -> List[models.LoginHistory]:
    """Получение истории входов пользователя"""
    return (
        db.query(models.LoginHistory)
        .filter(models.LoginHistory.user_id == user_id)
        .order_by(desc(models.LoginHistory.timestamp))
        .limit(limit)
        .all()
    )
