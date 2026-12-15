from email.utils import parseaddr

from . import classifier, gmail_client
from .config import CACHE
from .render import write_page
from .storage import save_cache


def sync(service, cache, path=CACHE):
    """Classify any emails not yet in the cache, saving and redrawing after each one."""
    ids = gmail_client.list_message_ids(service)
    new = [i for i in ids if i not in cache]
    print(f"{len(ids)} matching emails, {len(new)} new to classify.")
    for message_id in new:
        email = gmail_client.fetch_message(service, message_id)
        result = classifier.classify(email["from"], email["subject"], email["body"])
        name, addr = parseaddr(email["from"])
        cache[message_id] = {
            "company": result.get("company") or name or addr,
            "role": result.get("role", ""),
            "subject": email["subject"],
            "date": email["date"],
            "status": result.get("status", "Not job-related"),
        }
        save_cache(cache, path)
        write_page(cache)
    return cache
