import logging
from typing import Dict

import dns.resolver

logger = logging.getLogger("educorner.dns")


def verify_domain_txt_record(domain: str, expected_token: str) -> Dict[str, object]:
    """Perform a live DNS TXT lookup for _educorner.<domain> or <domain>."""
    cleaned = domain.strip().lower().rstrip(".")
    expected_value = f"educorner-verify={expected_token}"
    candidates = [f"_educorner.{cleaned}", cleaned]
    found_records = []

    resolver = dns.resolver.Resolver()
    resolver.timeout = 4.0
    resolver.lifetime = 6.0

    for host in candidates:
        try:
            answers = resolver.resolve(host, "TXT")
            for rdata in answers:
                txt = "".join(part.decode("utf-8", errors="ignore") for part in rdata.strings)
                found_records.append(f"{host}: {txt}")
                if expected_value in txt:
                    return {
                        "verified": True,
                        "matched_host": host,
                        "found_records": found_records,
                        "message": f"Verified TXT record on {host}",
                    }
        except Exception as exc:
            logger.debug("DNS TXT lookup on %s failed: %s", host, exc)

    return {
        "verified": False,
        "matched_host": None,
        "found_records": found_records,
        "expected_record": f"_educorner.{cleaned} TXT \"{expected_value}\"",
        "message": (
            f"TXT record '{expected_value}' was not found on _educorner.{cleaned} or {cleaned}. "
            "Publish the DNS TXT record and retry verification once DNS propagates."
        ),
    }
