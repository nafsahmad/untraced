"""Read-only access to HubSpot deals and contacts."""
import time

import requests

BASE_URL = "https://api.hubapi.com"
DEAL_PROPERTIES = ["dealname", "amount", "hs_is_closed", "hs_is_closed_won"]


class HubSpotError(Exception):
    """A problem we can explain to the person running the tool."""


class HubSpotClient:
    def __init__(self, token, utm_properties, base_url=BASE_URL):
        self.utm_properties = utm_properties  # {"source": "utm_source", ...}
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers["Authorization"] = f"Bearer {token}"

    def _request(self, method, path, **kwargs):
        """Make one call. Wait and retry if HubSpot is busy."""
        for attempt in range(5):
            reply = self.session.request(
                method, self.base_url + path, timeout=30, **kwargs
            )
            if reply.status_code == 429 or reply.status_code >= 500:
                time.sleep(2 ** attempt)
                continue
            if reply.status_code == 401:
                raise HubSpotError("HubSpot rejected the key. Check HUBSPOT_TOKEN in .env.")
            if reply.status_code == 403:
                raise HubSpotError("The key is missing a scope. It needs read access to contacts and deals.")
            if not reply.ok:
                raise HubSpotError(f"HubSpot returned {reply.status_code}: {reply.text[:300]}")
            return reply.json()
        raise HubSpotError("HubSpot stayed busy after 5 tries. Wait a minute and run it again.")

    def check_properties(self):
        """Stop early if a UTM property doesn't exist, or every deal would look untraced."""
        found = self._request("GET", "/crm/v3/properties/contacts")["results"]
        names = {p["name"] for p in found}
        absent = [p for p in self.utm_properties.values() if p not in names]
        if absent:
            raise HubSpotError("These contact properties don't exist: " + ", ".join(absent))

    def fetch_deals(self):
        """Get every deal, page by page, with the IDs of its contacts."""
        deals, after = [], None
        while True:
            params = {
                "limit": 100,
                "properties": ",".join(DEAL_PROPERTIES),
                "associations": "contacts",
            }
            if after:
                params["after"] = after
            page = self._request("GET", "/crm/v3/objects/deals", params=params)
            deals.extend(page["results"])
            after = page.get("paging", {}).get("next", {}).get("after")
            if not after:
                return deals

    def fetch_contacts(self, contact_ids):
        """Get UTM values for the contacts, 100 at a time."""
        contacts = {}
        ids = sorted(contact_ids)
        for start in range(0, len(ids), 100):
            body = {
                "properties": list(self.utm_properties.values()),
                "inputs": [{"id": i} for i in ids[start:start + 100]],
            }
            page = self._request("POST", "/crm/v3/objects/contacts/batch/read", json=body)
            for item in page["results"]:
                props = item["properties"]
                contacts[item["id"]] = {
                    field: props.get(name) for field, name in self.utm_properties.items()
                }
        return contacts

    def load(self):
        """Return deals in the simple shape the rest of the tool uses."""
        self.check_properties()
        raw_deals = self.fetch_deals()
        links = {}
        for deal in raw_deals:
            linked = deal.get("associations", {}).get("contacts", {}).get("results", [])
            links[deal["id"]] = {c["id"] for c in linked}  # a set removes repeats
        contacts = self.fetch_contacts(set().union(*links.values()))
        deals = []
        for deal in raw_deals:
            props = deal["properties"]
            closed = props.get("hs_is_closed") == "true"
            won = props.get("hs_is_closed_won") == "true"
            deals.append({
                "id": deal["id"],
                "name": props.get("dealname") or "(no name)",
                "amount": props.get("amount"),
                "lost": closed and not won,
                "contacts": [contacts[c] for c in links[deal["id"]] if c in contacts],
            })
        return deals
