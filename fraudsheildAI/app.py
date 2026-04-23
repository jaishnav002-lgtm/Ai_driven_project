import os
from pathlib import Path

import pandas as pd
import streamlit as st

from recommender import MovieRecommender, TMDBClient, create_sample_dataset


DATA_PATH = Path("movies.csv")
POSTER_PLACEHOLDER = "https://placehold.co/300x450?text=No+Poster"
ACTOR_PLACEHOLDER = "https://placehold.co/200x200?text=Actor"


def load_dataset() -> pd.DataFrame:
    if not DATA_PATH.exists():
        create_sample_dataset(DATA_PATH)

    data = pd.read_csv(DATA_PATH)

    required_columns = {"title", "genre", "actors", "rating"}
    missing_columns = required_columns.difference(data.columns)
    if missing_columns:
        raise ValueError(
            f"Dataset is missing required columns: {', '.join(sorted(missing_columns))}"
        )

    if "poster_url" not in data.columns:
        data["poster_url"] = data["title"].apply(build_poster_url)
    else:
        data["poster_url"] = data["poster_url"].fillna("").replace("", pd.NA)
        data["poster_url"] = data.apply(
            lambda row: row["poster_url"]
            if pd.notna(row["poster_url"])
            else build_poster_url(row["title"]),
            axis=1,
        )

    return data


def build_options(data: pd.DataFrame) -> tuple[list[str], list[str], list[str]]:
    genres = sorted(
        {
            genre.strip()
            for value in data["genre"].dropna()
            for genre in str(value).split(",")
            if genre.strip()
        }
    )
    movies = sorted(data["title"].dropna().astype(str).unique().tolist())
    actors = sorted(
        {
            actor.strip()
            for value in data["actors"].dropna()
            for actor in str(value).split(",")
            if actor.strip()
        }
    )

    return genres, movies, actors


@st.cache_data(show_spinner=False)
def build_poster_url(title: str) -> str:
    cleaned_title = str(title).strip().replace(" ", "+")
    return f"https://placehold.co/300x450?text={cleaned_title}" or POSTER_PLACEHOLDER


@st.cache_data(show_spinner=False)
def build_actor_image_url(actor_name: str) -> str:
    cleaned_name = str(actor_name).strip().replace(" ", "+")
    return f"https://placehold.co/200x200?text={cleaned_name}" or ACTOR_PLACEHOLDER


@st.cache_resource(show_spinner=False)
def get_tmdb_client() -> TMDBClient:
    return TMDBClient(
        access_token=os.getenv("TMDB_ACCESS_TOKEN"),
        api_key=None,
    )


@st.cache_data(show_spinner=False)
def fetch_tmdb_movie_data(title: str) -> dict:
    client = get_tmdb_client()
    if not client.is_configured:
        return {}

    try:
        movie = client.search_movie(title)
        if not movie:
            return {}

        movie_id = movie.get("id")
        details = client.get_movie_details(movie_id) if movie_id else {}
        if not details:
            details = movie

        return {
            "tmdb_movie_id": movie_id,
            "poster_url": client.build_image_url(details.get("poster_path")),
            "overview": details.get("overview"),
            "release_date": details.get("release_date"),
            "tmdb_rating": details.get("vote_average"),
            "tmdb_vote_count": details.get("vote_count"),
            "tmdb_url": (
                f"https://www.themoviedb.org/movie/{movie_id}" if movie_id else None
            ),
        }
    except Exception:
        return {}


@st.cache_data(show_spinner=False)
def get_movie_trailer(movie_id: int | None) -> str | None:
    if not movie_id:
        return None

    client = get_tmdb_client()
    if not client.is_configured:
        return None

    try:
        videos = client.get_movie_videos(movie_id)
        results = videos.get("results", []) if videos else []

        for video in results:
            if video.get("type") == "Trailer" and video.get("site") == "YouTube":
                key = video.get("key")
                if key:
                    return f"https://www.youtube.com/watch?v={key}"
    except Exception:
        return None

    return None


@st.cache_data(show_spinner=False)
def fetch_tmdb_actor_data(actor_name: str) -> dict:
    client = get_tmdb_client()
    if not client.is_configured:
        return {}

    try:
        person = client.search_person(actor_name)
        if not person:
            return {}

        person_id = person.get("id")
        return {
            "image_url": client.build_person_image_url(person.get("profile_path")),
            "known_for_department": person.get("known_for_department"),
            "tmdb_url": (
                f"https://www.themoviedb.org/person/{person_id}" if person_id else None
            ),
        }
    except Exception:
        return {}


def enrich_recommendations(recommendations: pd.DataFrame) -> pd.DataFrame:
    enriched_rows: list[dict] = []

    for _, movie in recommendations.iterrows():
        tmdb_data = fetch_tmdb_movie_data(str(movie["title"]))
        enriched_rows.append(
            {
                **movie.to_dict(),
                "tmdb_movie_id": tmdb_data.get("tmdb_movie_id"),
                "poster_url": tmdb_data.get("poster_url") or movie.get("poster_url"),
                "overview": tmdb_data.get("overview") or "Overview not available.",
                "release_date": tmdb_data.get("release_date") or "N/A",
                "tmdb_rating": tmdb_data.get("tmdb_rating"),
                "tmdb_vote_count": tmdb_data.get("tmdb_vote_count"),
                "tmdb_url": tmdb_data.get("tmdb_url"),
                "trailer_url": get_movie_trailer(tmdb_data.get("tmdb_movie_id")),
            }
        )

    return pd.DataFrame(enriched_rows)


def render_actor_cards(selected_actors: list[str]) -> None:
    if not selected_actors:
        return

    st.subheader("Selected Actors")
    columns = st.columns(min(4, len(selected_actors)))

    for index, actor in enumerate(selected_actors):
        actor_data = fetch_tmdb_actor_data(actor)
        with columns[index % len(columns)]:
            st.image(
                actor_data.get("image_url") or build_actor_image_url(actor),
                use_container_width=True,
            )
            st.markdown(
                f"<div style='text-align:center; font-weight:600; margin-top:0.35rem;'>{actor}</div>",
                unsafe_allow_html=True,
            )
            if actor_data.get("known_for_department"):
                st.caption(actor_data["known_for_department"])


def render_movie_grid(recommendations: pd.DataFrame) -> None:
    st.subheader("Top 5 Recommended Movies")
    columns = st.columns(3, gap="large")

    for index, movie in recommendations.iterrows():
        movie_id = movie.get("tmdb_movie_id") or f"movie-{index}"
        trailer_url = movie.get("trailer_url")
        trailer_state_key = f"show_trailer_{movie_id}"
        if trailer_state_key not in st.session_state:
            st.session_state[trailer_state_key] = False

        with columns[index % 3]:
            with st.container(border=True):
                st.markdown(
                    f"""
                    <div class="movie-card">
                        <img class="movie-poster" src="{movie.get("poster_url") or POSTER_PLACEHOLDER}" alt="{movie['title']} poster" />
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.markdown(f"### {movie['title']}")
                tmdb_rating = movie.get("tmdb_rating")
                if pd.notna(tmdb_rating):
                    st.caption(
                        f"Dataset Rating: {movie['rating']} | TMDB: {tmdb_rating:.1f} | Match Score: {movie['score']}"
                    )
                else:
                    st.caption(
                        f"Rating: {movie['rating']} | Match Score: {movie['score']}"
                    )
                st.write(movie["genre"])
                st.caption(f"Release Date: {movie.get('release_date', 'N/A')}")
                st.caption(f"Actors: {movie['actors']}")
                st.write(movie.get("overview", "Overview not available."))
                if st.button(
                    "Watch Trailer",
                    key=f"watch-trailer-{movie_id}",
                    disabled=not bool(trailer_url),
                    use_container_width=True,
                ):
                    st.session_state[trailer_state_key] = not st.session_state[
                        trailer_state_key
                    ]

                if not trailer_url:
                    st.caption("Trailer not available.")
                elif st.session_state[trailer_state_key]:
                    st.video(trailer_url)

                if movie.get("tmdb_url"):
                    st.markdown(f"[View on TMDB]({movie['tmdb_url']})")


def main() -> None:
    st.set_page_config(page_title="Movie Recommender", page_icon="🎬", layout="wide")
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 2rem;
            padding-bottom: 2rem;
        }
        div[data-testid="column"] {
            padding-top: 0.25rem;
        }
        .movie-card {
            overflow: hidden;
            border-radius: 0.75rem;
            margin-bottom: 0.75rem;
            background: #111827;
        }
        .movie-poster {
            width: 100%;
            display: block;
            border-radius: 0.75rem;
            transition: transform 0.25s ease;
        }
        .movie-poster:hover {
            transform: scale(1.04);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.title("Movie Recommendation System")
    st.write(
        "Choose your favorite genres, movies, and actors to get five movie recommendations."
    )
    tmdb_client = get_tmdb_client()
    if tmdb_client.is_configured:
        st.caption(
            "TMDB integration is enabled. Posters, release details, actor images, and trailers are fetched automatically."
        )
    else:
        st.info(
            "TMDB integration is available. Set `TMDB_ACCESS_TOKEN` to fetch live posters, movie details, actor images, and trailers."
        )
    st.caption(
        "This product uses the TMDB API but is not endorsed or certified by TMDB."
    )

    try:
        data = load_dataset()
    except Exception as exc:
        st.error(f"Unable to load dataset: {exc}")
        return

    genres, movies, actors = build_options(data)
    recommender = MovieRecommender(data)

    col1, col2, col3 = st.columns(3)

    with col1:
        selected_genres = st.multiselect("Favorite genres", genres)

    with col2:
        selected_movies = st.multiselect("Favorite movies", movies)

    with col3:
        selected_actors = st.multiselect("Favorite actors", actors)

    render_actor_cards(selected_actors)

    if st.button("Get Recommendations", type="primary"):
        with st.spinner("Generating movie recommendations and fetching TMDB trailers..."):
            recommendations = recommender.recommend(
                favorite_genres=selected_genres,
                favorite_movies=selected_movies,
                favorite_actors=selected_actors,
                top_n=5,
            )
            recommendations = enrich_recommendations(recommendations)

        if recommendations.empty:
            st.warning(
                "No recommendations found. Try selecting more preferences to improve matching."
            )
        else:
            render_movie_grid(recommendations)

    with st.expander("Preview dataset"):
        st.dataframe(data, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
