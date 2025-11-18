# actions/actions.py
from typing import Any, Text, Dict, List
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
import os
import psycopg2
import psycopg2.extras

# DB connection helper
def get_db_conn():
    return psycopg2.connect(
        host=os.environ.get("PG_HOST", "localhost"),
        port=int(os.environ.get("PG_PORT", 5432)),
        dbname=os.environ.get("PG_DATABASE", "crowdfund"),
        user=os.environ.get("PG_USER", "postgres"),
        password=os.environ.get("PG_PASSWORD", "postgres")
    )

class ActionShowDonationHistory(Action):
    def name(self) -> Text:
        return "action_show_donation_history"

    def run(self, dispatcher: CollectingDispatcher,
            tracker: Tracker,
            domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        
        # Example: try to get user email from metadata or slot
        user_email = None
        # If your frontend passes metadata in the message, Rasa stores it in tracker.latest_message["metadata"]
        metadata = tracker.latest_message.get("metadata", {})
        user_email = metadata.get("email") if metadata else None

        if not user_email:
            dispatcher.utter_message(text="I couldn't find your account info. Please login or provide your email.")
            return []

        try:
            conn = get_db_conn()
            cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            sql = """
              SELECT donation_id, campaign_id, amount, donated_at, payment_status
              FROM donations
              WHERE donor_email = %s
              ORDER BY donated_at DESC
              LIMIT 20;
            """
            cur.execute(sql, (user_email,))
            rows = cur.fetchall()
            if not rows:
                dispatcher.utter_message(text="You have no donations recorded.")
            else:
                lines = []
                for r in rows:
                    lines.append(f"ID {r['donation_id']}: ₹{r['amount']} to campaign {r['campaign_id']} on {r['donated_at'].strftime('%Y-%m-%d')} (status: {r['payment_status']})")
                text = "Here are your latest donations:\n" + "\n".join(lines)
                dispatcher.utter_message(text=text)
            cur.close()
            conn.close()
        except Exception as e:
            dispatcher.utter_message(text=f"Sorry, I couldn't get your donation history due to an error: {e}")
        return []

class ActionTrackCampaignProgress(Action):
    def name(self) -> Text:
        return "action_track_campaign_progress"

    def run(self, dispatcher: CollectingDispatcher,
            tracker: Tracker,
            domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        
        # try to extract campaign id entity (if your NLU extracts it) or metadata slot
        entities = tracker.latest_message.get("entities", [])
        campaign_id = None
        for ent in entities:
            if ent.get("entity") in ("campaign_id", "campaign"):
                campaign_id = ent.get("value")
        
        # fallback: metadata
        metadata = tracker.latest_message.get("metadata", {})
        if not campaign_id:
            campaign_id = metadata.get("campaign_id")
        
        if not campaign_id:
            dispatcher.utter_message(text="Please provide the campaign id you'd like to track (e.g., 'track campaign 5').")
            return []

        try:
            conn = get_db_conn()
            cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            sql = """
              SELECT goal_amount, COALESCE(sum(d.amount),0) as raised
              FROM campaigns c
              LEFT JOIN donations d ON c.campaign_id = d.campaign_id AND d.payment_status='SUCCESS'
              WHERE c.campaign_id = %s
              GROUP BY c.goal_amount;
            """
            cur.execute(sql, (int(campaign_id),))
            row = cur.fetchone()
            if not row:
                dispatcher.utter_message(text=f"Campaign with id {campaign_id} not found.")
            else:
                goal = float(row['goal_amount'])
                raised = float(row['raised'])
                pct = (raised/goal*100) if goal>0 else 0
                dispatcher.utter_message(text=f"Campaign {campaign_id} has raised ₹{raised:.2f} / ₹{goal:.2f} ({pct:.1f}%).")
            cur.close()
            conn.close()
        except Exception as e:
            dispatcher.utter_message(text=f"Could not retrieve campaign progress: {e}")
        return []
