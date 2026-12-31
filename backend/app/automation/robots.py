"""robots.txt evaluation helper honoring site crawling permissions."""

from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser


def can_fetch_from_robots_txt(robots_txt_content: str, url: str, user_agent: str) -> bool:
    """Evaluate a robots.txt policy string for the given URL and user-agent."""
    if not robots_txt_content.strip():
        return True
    parser = RobotFileParser()
    parser.parse(robots_txt_content.splitlines())
    return parser.can_fetch(user_agent, url)


def robots_txt_url_for(target_url: str) -> str:
    parsed = urlparse(target_url)
    return f"{parsed.scheme}://{parsed.netloc}/robots.txt"
