from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pandas as pd
import requests


SAMPLE_MOVIES = [
    {
        "title": "Inception",
        "genre": "Action, Sci-Fi, Thriller",
        "actors": "Leonardo DiCaprio, Joseph Gordon-Levitt, Elliot Page",
        "rating": 8.8,
        "poster_url": "https://placehold.co/300x450?text=Inception",
    },
    {
        "title": "The Dark Knight",
        "genre": "Action, Crime, Drama",
        "actors": "Christian Bale, Heath Ledger, Aaron Eckhart",
        "rating": 9.0,
        "poster_url": "https://placehold.co/300x450?text=The+Dark+Knight",
    },
    {
        "title": "Interstellar",
        "genre": "Adventure, Drama, Sci-Fi",
        "actors": "Matthew McConaughey, Anne Hathaway, Jessica Chastain",
        "rating": 8.7,
        "poster_url": "https://placehold.co/300x450?text=Interstellar",
    },
    {
        "title": "Titanic",
        "genre": "Drama, Romance",
        "actors": "Leonardo DiCaprio, Kate Winslet, Billy Zane",
        "rating": 7.9,
        "poster_url": "https://placehold.co/300x450?text=Titanic",
    },
    {
        "title": "Avengers: Endgame",
        "genre": "Action, Adventure, Sci-Fi",
        "actors": "Robert Downey Jr., Chris Evans, Scarlett Johansson",
        "rating": 8.4,
        "poster_url": "https://placehold.co/300x450?text=Avengers+Endgame",
    },
    {
        "title": "La La Land",
        "genre": "Comedy, Drama, Music",
        "actors": "Ryan Gosling, Emma Stone, John Legend",
        "rating": 8.0,
        "poster_url": "https://placehold.co/300x450?text=La+La+Land",
    },
    {
        "title": "The Matrix",
        "genre": "Action, Sci-Fi",
        "actors": "Keanu Reeves, Laurence Fishburne, Carrie-Anne Moss",
        "rating": 8.7,
        "poster_url": "https://placehold.co/300x450?text=The+Matrix",
    },
    {
        "title": "Forrest Gump",
        "genre": "Drama, Romance",
        "actors": "Tom Hanks, Robin Wright, Gary Sinise",
        "rating": 8.8,
        "poster_url": "https://placehold.co/300x450?text=Forrest+Gump",
    },
    {
        "title": "The Shawshank Redemption",
        "genre": "Drama",
        "actors": "Tim Robbins, Morgan Freeman, Bob Gunton",
        "rating": 9.3,
        "poster_url": "https://placehold.co/300x450?text=Shawshank+Redemption",
    },
    {
        "title": "Iron Man",
        "genre": "Action, Adventure, Sci-Fi",
        "actors": "Robert Downey Jr., Gwyneth Paltrow, Terrence Howard",
        "rating": 7.9,
        "poster_url": "https://placehold.co/300x450?text=Iron+Man",
    },
    {
        "title": "The Wolf of Wall Street",
        "genre": "Biography, Comedy, Crime",
        "actors": "Leonardo DiCaprio, Jonah Hill, Margot Robbie",
        "rating": 8.2,
        "poster_url": "https://placehold.co/300x450?text=Wolf+of+Wall+Street",
    },
    {
        "title": "Barbie",
        "genre": "Adventure, Comedy, Fantasy",
        "actors": "Margot Robbie, Ryan Gosling, America Ferrera",
        "rating": 6.9,
        "poster_url": "https://placehold.co/300x450?text=Barbie",
    },
]


def create_sample_dataset(path: str | Path) -> None:
    dataset_path = Path(path)
    data = pd.DataFrame(SAMPLE_MOVIES)
    data.to_csv(dataset_path, index=False)


class TMDBClient:
    BASE_URL = "https://api.themoviedb.org/3"
    IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w500"
    PERSON_IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w300"

    def __init__(
        self,
        access_token: str | None = None,
        api_key: str | None = None,
        timeout: int = 10,
    ) -> None:
        self.access_token = access_token or os.getenv("TMDB_ACCESS_TOKEN")
        self.api_key = api_key or os.getenv("TMDB_API_KEY")
        self.timeout = timeout

    @property
    def is_configured(self) -> bool:
        return bool(self.access_token or self.api_key)

    def _request(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any] | None:
        if not self.is_configured:
            return None

        headers = {"accept": "application/json"}
        request_params = params.copy()

        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"
        elif self.api_key:
            request_params["api_key"] = self.api_key

        response = requests.get(
            f"{self.BASE_URL}{endpoint}",
            headers=headers,
            params=request_params,
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()

    def search_movie(self, movie_name: str) -> dict[str, Any] | None:
        data = self._request(
            "/search/movie",
            {
                "query": movie_name,
                "include_adult": "false",
                "language": "en-US",
                "page": 1,
            },
        )
        results = data.get("results", []) if data else []
        return results[0] if results else None

    def get_movie_details(self, movie_id: int) -> dict[str, Any] | None:
        return self._request(
            f"/movie/{movie_id}",
            {"language": "en-US"},
        )

    def get_movie_videos(self, movie_id: int) -> dict[str, Any] | None:
        return self._request(
            f"/movie/{movie_id}/videos",
            {"language": "en-US"},
        )

    def search_person(self, actor_name: str) -> dict[str, Any] | None:
        data = self._request(
            "/search/person",
            {
                "query": actor_name,
                "include_adult": "false",
                "language": "en-US",
                "page": 1,
            },
        )
        results = data.get("results", []) if data else []
        return results[0] if results else None

    def build_image_url(self, poster_path: str | None) -> str | None:
        if not poster_path:
            return None
        return f"{self.IMAGE_BASE_URL}{poster_path}"

    def build_person_image_url(self, profile_path: str | None) -> str | None:
        if not profile_path:
            return None
        return f"{self.PERSON_IMAGE_BASE_URL}{profile_path}"


class MovieRecommender:
    def __init__(self, data: pd.DataFrame) -> None:
        self.data = data.copy()
        self.data["genre_list"] = self.data["genre"].fillna("").apply(self._split_values)
        self.data["actor_list"] = self.data["actors"].fillna("").apply(self._split_values)

    @staticmethod
    def _split_values(value: str) -> list[str]:
        return [item.strip() for item in str(value).split(",") if item.strip()]

    def recommend(
        self,
        favorite_genres: list[str],
        favorite_movies: list[str],
        favorite_actors: list[str],
        top_n: int = 5,
    ) -> pd.DataFrame:
        recommendations = self.data.copy()

        genre_preferences = {genre.strip().lower() for genre in favorite_genres}
        movie_preferences = {movie.strip().lower() for movie in favorite_movies}
        actor_preferences = {actor.strip().lower() for actor in favorite_actors}

        recommendations["score"] = recommendations.apply(
            lambda row: self._calculate_score(
                row=row,
                genre_preferences=genre_preferences,
                movie_preferences=movie_preferences,
                actor_preferences=actor_preferences,
            ),
            axis=1,
        )

        if movie_preferences:
            recommendations = recommendations[
                ~recommendations["title"].str.lower().isin(movie_preferences)
            ]

        recommendations = recommendations.sort_values(
            by=["score", "rating"], ascending=[False, False]
        )

        return recommendations.head(top_n).reset_index(drop=True)

    def _calculate_score(
        self,
        row: pd.Series,
        genre_preferences: set[str],
        movie_preferences: set[str],
        actor_preferences: set[str],
    ) -> float:
        score = 0.0

        row_genres = {genre.lower() for genre in row["genre_list"]}
        row_actors = {actor.lower() for actor in row["actor_list"]}
        row_title = str(row["title"]).strip().lower()

        genre_matches = len(row_genres.intersection(genre_preferences))
        actor_matches = len(row_actors.intersection(actor_preferences))

        score += genre_matches * 3.0
        score += actor_matches * 2.0

        if row_title in movie_preferences:
            score -= 100.0

        score += float(row["rating"]) / 10.0
        return round(score, 2)
