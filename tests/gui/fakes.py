"""Dobles de los servicios externos."""
import copy
from datetime import UTC, datetime, timedelta

from keyring.backend import KeyringBackend

from bloguero.models import Blog, Post

START = datetime(2026, 1, 1, tzinfo=UTC)


class MemoryKeyring(KeyringBackend):
    priority = 1

    def __init__(self):
        super().__init__()
        self.values = {}

    def get_password(self, service, username):
        return self.values.get((service, username))

    def set_password(self, service, username, password):
        self.values[service, username] = password

    def delete_password(self, service, username):
        del self.values[service, username]


def post(post_id, title, status="draft", blog_id="b1", **extra):
    values = {"html": f"<p>Texto de {title}</p>", "updated": START, **extra}
    return Post(id=post_id, blog_id=blog_id, title=title, status=status, **values)


class FakeBlogger:
    """La parte de BloggerClient que usa la ventana. `writes` anota todo lo que modificaría el blog."""

    def __init__(self):
        self.blogs = [Blog("b1", "Primer blog", "https://uno.invalid"),
                      Blog("b2", "Segundo blog", "https://dos.invalid")]
        self.posts = {p.id: p for p in (post("p1", "Borrador"), post("p2", "Publicada", "live"),
                                        post("p3", "Del segundo", blog_id="b2"))}
        self.writes = []
        self.failure = None
        self.published_at = None
        self._clock = START

    def _check(self):
        if self.failure:
            raise self.failure

    def _touch(self, item, action):
        self._clock += timedelta(minutes=1)
        item.updated = self._clock
        self.writes.append((action, item.id))
        return copy.deepcopy(item)

    def list_my_blogs(self):
        self._check()
        return copy.deepcopy(self.blogs)

    def list_posts(self, blog_id):
        self._check()
        return copy.deepcopy([p for p in self.posts.values() if p.blog_id == blog_id])

    def get_post(self, _blog_id, post_id):
        self._check()
        return copy.deepcopy(self.posts[post_id])

    def create_post(self, blog_id, title, html, is_draft, labels=None):
        self._check()
        item = post("nueva", title, "draft" if is_draft else "live", blog_id, html=html,
                    labels=labels or [])
        self.posts[item.id] = item
        return self._touch(item, "create")

    def update_post(self, _blog_id, post_id, title, html, labels=None):
        self._check()
        item = self.posts[post_id]
        item.title, item.html, item.labels = title, html, labels or []
        return self._touch(item, "update")

    def publish_post(self, _blog_id, post_id, publish_date=None):
        self._check()
        item = self.posts[post_id]
        self.published_at = publish_date
        item.status = "scheduled" if publish_date else "live"
        item.published = publish_date
        return self._touch(item, "publish")

    def revert_post(self, _blog_id, post_id):
        self._check()
        self.posts[post_id].status = "draft"
        return self._touch(self.posts[post_id], "revert")

    def delete_post(self, _blog_id, post_id):
        self._check()
        del self.posts[post_id]
        self.writes.append(("delete", post_id))
