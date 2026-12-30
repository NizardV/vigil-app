"""API de la page Veille. Les routes qui modifient exigent le jeton CSRF en plus du compte de l'admin."""

from datetime import datetime

from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from ninja import Router, Schema
from ninja.decorators import decorate_view
from ninja.errors import HttpError
from ninja.utils import check_csrf

from modules.watch import services as watch
from modules.watch.models import Article, Source, Story, Theme

router = Router()


def staff_write(request: HttpRequest):
    if check_csrf(request):
        raise HttpError(403, "Session expirée : recharge la page.")
    user = request.user
    return user if user.is_authenticated and user.is_staff else None


class ThemeChip(Schema):
    id: int
    name: str


class StoryRow(Schema):
    id: int
    title: str
    summary: str
    sources: int
    followed: bool
    updated_at: datetime
    image: str
    server: str | None
    concerned: bool


class Item(Schema):
    id: int
    title: str
    summary: str
    url: str
    source: str
    theme: str
    is_video: bool
    image: str
    published_at: datetime
    reason: str
    kind: str
    liked: bool
    saved: bool


class Watch(Schema):
    themes: list[ThemeChip]
    stories: list[StoryRow]
    items: list[Item]


class StoryDetail(StoryRow):
    items: list[Item]


class SourceOut(Schema):
    id: int
    name: str
    url: str
    kind: str
    failing: bool


class ThemeOut(Schema):
    id: int
    name: str
    description: str
    category: str
    followed: bool
    custom: bool
    sources: list[SourceOut]


class Name(Schema):
    name: str


class Url(Schema):
    url: str


class Followed(Schema):
    followed: bool


class ArticleChange(Schema):
    """Seuls les champs présents sont appliqués."""

    rating: int | None = None
    saved: bool | None = None
    opened: bool | None = None


def _item(article: Article, reason: str = "", kind: str = "") -> Item:
    analysis = getattr(article, "analysis", None)
    return Item(
        id=article.pk,
        title=(analysis and analysis.title_fr) or article.title,
        summary=analysis.summary if analysis else "",
        url=article.url,
        source=article.source.name or article.source.url,
        theme=article.source.theme.name,
        is_video=article.source.kind == Source.Kind.YOUTUBE,
        image=article.image_url,
        published_at=article.published_at or article.fetched_at,
        reason=reason,
        kind=kind,
        liked=any(f.rating == 1 for f in article.feedbacks.all()),
        saved=article.saved_at is not None,
    )


def _story(story: Story) -> dict:
    note = watch.server_note(story)
    image = story.articles.exclude(image_url="").values_list("image_url", flat=True).first()
    return {
        "id": story.pk,
        "title": story.title,
        "summary": story.summary,
        "sources": story.sources,
        "followed": story.followed,
        "updated_at": story.updated_at,
        "image": image or "",
        "server": note["text"] if note else None,
        "concerned": bool(note and note["concerned"]),
    }


def _theme(theme: Theme) -> ThemeOut:
    return ThemeOut(
        id=theme.pk,
        name=theme.name,
        description=theme.description,
        category=theme.category,
        followed=theme.followed,
        custom=theme.custom,
        sources=[
            SourceOut(id=s.pk, name=str(s), url=s.url, kind=s.get_kind_display(), failing=s.failures >= 3)
            for s in theme.sources.all()
        ],
    )


@router.get("", response=Watch)
@decorate_view(never_cache)
def page(request, theme: int | None = None, saved: bool = False):
    now = timezone.now()
    chips = [ThemeChip(id=t.pk, name=t.name) for t in Theme.objects.filter(followed=True)]
    if saved:
        items = [_item(a) for a in watch.saved_articles().prefetch_related("feedbacks")]
        return Watch(themes=chips, stories=[], items=items)
    return Watch(
        themes=chips,
        stories=[StoryRow(**_story(s)) for s in watch.top_stories(now, theme_id=theme)],
        items=[_item(s.article, s.reason, s.kind) for s in watch.for_you(now, theme_id=theme)],
    )


@router.get("/stories/{int:story_id}", response=StoryDetail)
@decorate_view(never_cache)
def story_detail(request, story_id: int):
    story = get_object_or_404(watch.visible_stories(), pk=story_id)
    articles = (
        story.articles.filter(source__theme__followed=True)
        .select_related("source__theme", "analysis")
        .prefetch_related("feedbacks")
        .order_by("-published_at")
    )
    return StoryDetail(**_story(story), items=[_item(a) for a in articles])


@router.post("/stories/{int:story_id}", response={204: None}, auth=staff_write)
def follow_story(request, story_id: int, data: Followed):
    watch.follow_story(get_object_or_404(Story, pk=story_id), data.followed)
    return 204, None


@router.post("/articles/{int:article_id}", response={204: None}, auth=staff_write)
def change_article(request, article_id: int, data: ArticleChange):
    article = get_object_or_404(Article, pk=article_id)
    sent = data.model_fields_set
    if "rating" in sent:
        if data.rating not in (None, 1, -1):
            raise HttpError(422, "Avis invalide.")
        watch.rate(article, data.rating)
    if "saved" in sent:
        watch.save_for_later(article, bool(data.saved))
    if data.opened:
        watch.mark_opened(article)
    return 204, None


@router.get("/themes", response=list[ThemeOut])
@decorate_view(never_cache)
def themes(request):
    return [_theme(t) for t in Theme.objects.prefetch_related("sources")]


@router.post("/themes", response=ThemeOut, auth=staff_write)
def add_theme(request, data: Name):
    try:
        return _theme(watch.add_theme(data.name))
    except watch.WatchError as exc:
        raise HttpError(400, str(exc)) from None


@router.post("/themes/{int:theme_id}", response={204: None}, auth=staff_write)
def follow_theme(request, theme_id: int, data: Followed):
    watch.follow_theme(get_object_or_404(Theme, pk=theme_id), data.followed)
    return 204, None


@router.delete("/themes/{int:theme_id}", response={204: None}, auth=staff_write)
def delete_theme(request, theme_id: int):
    try:
        watch.delete_theme(get_object_or_404(Theme, pk=theme_id))
    except watch.WatchError as exc:
        raise HttpError(400, str(exc)) from None
    return 204, None


@router.post("/themes/{int:theme_id}/sources", response=ThemeOut, auth=staff_write)
def add_source(request, theme_id: int, data: Url):
    theme = get_object_or_404(Theme, pk=theme_id)
    try:
        watch.add_source(theme, data.url)
    except watch.WatchError as exc:
        raise HttpError(400, str(exc)) from None
    return _theme(theme)


@router.delete("/sources/{int:source_id}", response={204: None}, auth=staff_write)
def delete_source(request, source_id: int):
    get_object_or_404(Source, pk=source_id).delete()
    return 204, None
