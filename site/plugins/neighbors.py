"""Populate `prev_article` / `next_article` on each Article.

Convention: "previous" = older post, "next" = newer post.
Sort explicitly by date so we don't depend on `article_generator.articles`
iteration order, which has flipped between Pelican versions.
"""

from pelican import signals


def set_neighbors(article_generator):
    articles = sorted(article_generator.articles, key=lambda a: a.date)
    for i, article in enumerate(articles):
        article.prev_article = articles[i - 1] if i > 0 else None
        article.next_article = articles[i + 1] if i < len(articles) - 1 else None


def register():
    signals.article_generator_finalized.connect(set_neighbors)
