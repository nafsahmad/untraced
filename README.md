# Untraced

Shows how much of a HubSpot pipeline can't be traced back to a campaign, in dollars, and which deals to fix first.

On the sample data: **$139,500 of $293,500 (47.5%) can't be traced.** All sample contacts, companies and amounts are made up.



![Untraced report showing $139,500 of a $293,500 pipeline can't be traced to a campaign, with the deals to fix first](images/report.png)

*Sample data in a test HubSpot account. All contacts, companies and amounts are made up.*

## Try it without a HubSpot account

    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    python untraced.py --sample --check

Then open `output/report.html`.

## Run it on HubSpot

1. Create a service key with `crm.objects.contacts.read`, `crm.objects.deals.read` and `crm.schemas.contacts.read`.
2. Copy `.env.example` to `.env` and paste the key in.
3. If your UTM properties have other names, change them in `.env`.
4. Run `python untraced.py`.

The tool only reads. It never changes anything in HubSpot.

## How it decides

| Status | Meaning | Traceable |
| --- | --- | --- |
| clean | Source, medium and campaign are filled in and usable | Yes |
| untidy | Usable, but with capitals or spaces that split reports | Yes |
| partial | One or two UTMs are blank | No |
| broken | A placeholder, junk value or link is in the field | No |
| missing | All three are blank | No |
| no_contact | No contact is linked to the deal | No |

Each deal is counted once. If it has several contacts, the best one decides. Lost deals are left out.

## Limits

- A deal with no UTMs isn't always a tracking mistake. Referrals and organic search don't carry them.
- It reads the UTM values stored now, so it can't see values that were overwritten.
- It adds up the deal amount field and assumes one currency.

## Tests

    python -m pytest
