from fastapi import FastAPI, Depends, HTTPException, status, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import timedelta
import logging

import models
import schemas
import crud
from database import engine, get_db
from auth import (
    authenticate_user,
    create_access_token,
    get_current_active_user,
    ACCESS_TOKEN_EXPIRE_MINUTES,
    get_current_user
)

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Создаем таблицы в БД
models.Base.metadata.create_all(bind=engine)

# Создание приложения FastAPI
app = FastAPI(
    title="Movie Tracker API",
    description="REST API для учета просмотренных фильмов с рейтингами и отзывами",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)


# ========== Эндпоинты аутентификации ==========
@app.post(
    "/auth/register",
    response_model=schemas.UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация нового пользователя",
    description="Создание нового аккаунта пользователя"
)
def register(user: schemas.UserCreate, db: Session = Depends(get_db)):
    """Регистрация нового пользователя"""
    # Проверка уникальности имени пользователя
    db_user = crud.get_user_by_username(db, username=user.username)
    if db_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Имя пользователя уже занято"
        )

    # Проверка уникальности email
    db_user_email = crud.get_user_by_email(db, email=user.email)
    if db_user_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email уже зарегистрирован"
        )

    return crud.create_user(db=db, user=user)


@app.post(
    "/auth/login",
    response_model=schemas.Token,
    summary="Аутентификация пользователя",
    description="Вход в систему и получение JWT токена"
)
async def login(
    request: Request,
    user_data: schemas.UserLogin,
    db: Session = Depends(get_db)
):
    """Аутентификация пользователя"""
    user = authenticate_user(db, user_data.username, user_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверное имя пользователя или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Добавляем запись в историю входов
    crud.add_login_history(
        db=db,
        user_id=user.id,
        login_type="jwt",
        ip_address=request.client.host if request.client else "unknown",
        user_agent=request.headers.get("user-agent", "")
    )

    # Создаем токен доступа
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username},
        expires_delta=access_token_expires
    )

    return {"access_token": access_token, "token_type": "bearer"}


# ========== Эндпоинты фильмов (CRUD) ==========
@app.post(
    "/movies/",
    response_model=schemas.MovieResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Создание нового фильма",
    description="Добавление нового фильма в базу данных. Требуется аутентификация."
)
def create_movie(
    movie: schemas.MovieCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Создание нового фильма"""
    logger.info(f"User {current_user.username} creating movie: {movie.title}")
    return crud.create_movie(db=db, movie=movie)


@app.get(
    "/movies/",
    response_model=List[schemas.MovieResponse],
    summary="Получение списка фильмов",
    description="Получение списка фильмов с пагинацией и фильтрацией"
)
def read_movies(
    skip: int = Query(0, ge=0, description="Количество фильмов для пропуска"),
    limit: int = Query(100, ge=1, le=1000, description="Количество фильмов на странице"),
    title: Optional[str] = Query(None, description="Поиск по названию"),
    genre: Optional[str] = Query(None, description="Фильтр по жанру"),
    year: Optional[int] = Query(None, ge=1900, le=2100, description="Фильтр по году"),
    min_rating: Optional[float] = Query(None, ge=0, le=10, description="Минимальный рейтинг"),
    is_oscar_winner: Optional[bool] = Query(None, description="Фильтр по наличию Оскара"),
    db: Session = Depends(get_db)
):
    """Получение списка фильмов"""
    search_params = {
        "title": title,
        "genre": genre,
        "year": year,
        "min_rating": min_rating,
        "is_oscar_winner": is_oscar_winner
    }
    # Удаляем None значения
    search_params = {k: v for k, v in search_params.items() if v is not None}

    movies = crud.get_movies(
        db,
        skip=skip,
        limit=limit,
        search_params=search_params if search_params else None
    )
    return movies


@app.get(
    "/movies/{movie_id}",
    response_model=schemas.MovieResponse,
    summary="Получение фильма по ID",
    description="Получение полной информации о фильме"
)
def read_movie(movie_id: int, db: Session = Depends(get_db)):
    """Получение фильма по ID"""
    db_movie = crud.get_movie(db, movie_id=movie_id)
    if db_movie is None:
        raise HTTPException(status_code=404, detail="Фильм не найден")
    return db_movie


@app.put(
    "/movies/{movie_id}",
    response_model=schemas.MovieResponse,
    summary="Обновление информации о фильме",
    description="Обновление данных фильма. Требуется аутентификация."
)
def update_movie(
    movie_id: int,
    movie_update: schemas.MovieUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Обновление фильма"""
    db_movie = crud.get_movie(db, movie_id=movie_id)
    if db_movie is None:
        raise HTTPException(status_code=404, detail="Фильм не найден")

    logger.info(f"User {current_user.username} updating movie ID {movie_id}")
    updated_movie = crud.update_movie(db=db, movie_id=movie_id, movie_update=movie_update)
    if not updated_movie:
        raise HTTPException(status_code=404, detail="Фильм не найден")

    return updated_movie


@app.delete(
    "/movies/{movie_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удаление фильма",
    description="Удаление фильма из базы данных. Требуется аутентификация."
)
def delete_movie(
    movie_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Удаление фильма"""
    db_movie = crud.get_movie(db, movie_id=movie_id)
    if db_movie is None:
        raise HTTPException(status_code=404, detail="Фильм не найден")

    logger.info(f"User {current_user.username} deleting movie ID {movie_id}")
    success = crud.delete_movie(db=db, movie_id=movie_id)
    if not success:
        raise HTTPException(status_code=404, detail="Фильм не найден")

    return None


# ========== Эндпоинты отзывов (CRUD) ==========
@app.post(
    "/reviews/",
    response_model=schemas.ReviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Добавление отзыва",
    description="Добавление отзыва к фильму. Требуется аутентификация."
)
def create_review(
    review: schemas.ReviewCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Добавление отзыва"""
    # Проверяем существование фильма
    movie = crud.get_movie(db, review.movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Фильм не найден")

    logger.info(f"User {current_user.username} adding review for movie ID {review.movie_id}")
    db_review = crud.create_review(db=db, review=review, user_id=current_user.id)
    if not db_review:
        raise HTTPException(
            status_code=400,
            detail="Не удалось создать отзыв. Возможно, вы уже оставляли отзыв на этот фильм."
        )

    return db_review


@app.get(
    "/movies/{movie_id}/reviews",
    response_model=List[schemas.ReviewResponse],
    summary="Получение отзывов фильма",
    description="Получение всех отзывов для указанного фильма"
)
def read_movie_reviews(
    movie_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db)
):
    """Получение отзывов фильма"""
    # Проверяем существование фильма
    movie = crud.get_movie(db, movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Фильм не найден")

    return crud.get_reviews_for_movie(db=db, movie_id=movie_id, skip=skip, limit=limit)


@app.get(
    "/users/me/reviews",
    response_model=List[schemas.ReviewResponse],
    summary="Получение отзывов пользователя",
    description="Получение всех отзывов текущего пользователя"
)
def read_user_reviews(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Получение отзывов пользователя"""
    return crud.get_user_reviews(db=db, user_id=current_user.id)


@app.delete(
    "/reviews/{review_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удаление отзыва",
    description="Удаление собственного отзыва. Требуется аутентификация."
)
def delete_review(
    review_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Удаление отзыва"""
    success = crud.delete_review(db=db, review_id=review_id, user_id=current_user.id)
    if not success:
        raise HTTPException(
            status_code=404,
            detail="Отзыв не найден или у вас нет прав на его удаление"
        )

    return None


# ========== Эндпоинты просмотренных фильмов ==========
@app.post(
    "/movies/{movie_id}/watch",
    response_model=schemas.WatchedMovieResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Отметить фильм как просмотренный",
    description="Добавление фильма в список просмотренных. Требуется аутентификация."
)
def mark_as_watched(
    movie_id: int,
    user_rating: Optional[int] = Query(None, ge=1, le=5, description="Оценка пользователя (1-5)"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Отметить фильм как просмотренный"""
    # Проверяем существование фильма
    movie = crud.get_movie(db, movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Фильм не найден")

    logger.info(f"User {current_user.username} marking movie ID {movie_id} as watched")
    watched_movie = crud.add_watched_movie(
        db=db,
        user_id=current_user.id,
        movie_id=movie_id,
        rating=user_rating
    )

    if not watched_movie:
        raise HTTPException(status_code=400, detail="Не удалось добавить фильм в просмотренные")

    return watched_movie


@app.get(
    "/users/me/watched",
    response_model=List[schemas.MovieResponse],
    summary="Получение просмотренных фильмов",
    description="Получение списка фильмов, отмеченных как просмотренные текущим пользователем"
)
def get_watched_movies(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Получение просмотренных фильмов"""
    watched = crud.get_watched_movies(db=db, user_id=current_user.id)
    movies = []
    for w in watched:
        movie = crud.get_movie(db, w.movie_id)
        if movie:
            movies.append(movie)
    return movies


@app.delete(
    "/movies/{movie_id}/watch",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удаление из просмотренных",
    description="Удаление фильма из списка просмотренных. Требуется аутентификация."
)
def remove_from_watched(
    movie_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Удаление фильма из просмотренных"""
    success = crud.remove_watched_movie(db=db, user_id=current_user.id, movie_id=movie_id)
    if not success:
        raise HTTPException(status_code=404, detail="Фильм не найден в списке просмотренных")

    return None


# ========== Эндпоинты пользователя ==========
@app.get(
    "/users/me",
    response_model=schemas.UserResponse,
    summary="Информация о текущем пользователе",
    description="Получение информации о текущем аутентифицированном пользователе"
)
def read_users_me(current_user: models.User = Depends(get_current_active_user)):
    """Информация о текущем пользователе"""
    return current_user


@app.get(
    "/users/me/history",
    response_model=List[dict],
    summary="История входов",
    description="Получение истории входов текущего пользователя"
)
def get_login_history(
    limit: int = Query(10, ge=1, le=50, description="Количество записей"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """История входов пользователя"""
    history = crud.get_user_login_history(db=db, user_id=current_user.id, limit=limit)
    return [
        {
            "id": h.id,
            "login_type": h.login_type,
            "ip_address": h.ip_address,
            "user_agent": h.user_agent,
            "timestamp": h.timestamp.isoformat()
        }
        for h in history
    ]


# ========== Статистика и поиск ==========
@app.get(
    "/stats",
    summary="Статистика",
    description="Получение статистики по базе данных"
)
def get_stats(db: Session = Depends(get_db)):
    """Статистика"""
    from sqlalchemy import func

    movie_count = db.query(func.count(models.Movie.id)).scalar()
    user_count = db.query(func.count(models.User.id)).scalar()
    review_count = db.query(func.count(models.Review.id)).scalar()

    return {
        "movies": movie_count,
        "users": user_count,
        "reviews": review_count,
        "avg_movie_rating": db.query(func.avg(models.Movie.rating)).scalar() or 0
    }


@app.get(
    "/search",
    response_model=List[schemas.MovieResponse],
    summary="Поиск фильмов",
    description="Поиск фильмов по названию и жанру"
)
def search_movies(
    q: str = Query(..., min_length=2, description="Поисковый запрос"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db)
):
    """Поиск фильмов"""
    movies = (
        db.query(models.Movie)
        .filter(
            models.Movie.title.ilike(f"%{q}%") |
            models.Movie.genre.ilike(f"%{q}%") |
            models.Movie.description.ilike(f"%{q}%")
        )
        .offset(skip)
        .limit(limit)
        .all()
    )
    return movies


# ========== Обработка ошибок ==========
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Обработчик HTTP исключений"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "status_code": exc.status_code
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Обработчик общих исключений"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Внутренняя ошибка сервера",
            "status_code": 500
        },
    )


# ========== Health check ==========
@app.get(
    "/health",
    summary="Health check",
    description="Проверка работоспособности API"
)
def health_check():
    """Health check"""
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}


# ========== Корневой эндпоинт ==========
@app.get("/")
def read_root():
    """Корневой эндпоинт с информацией о API"""
    return {
        "message": "Добро пожаловать в Movie Tracker API",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc"
    }


# Запуск приложения
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8155)
