# SIDAZ Sentinel · Instagram App Review draft

[Meta review requests](https://developers.facebook.com/apps/3055304698142225/app-review/submissions/) · [Dashboard](https://api-production-041975f4.up.railway.app/dashboard/)

## Purpose and data use

SIDAZ Sentinel is an investigative hackathon prototype for controlled, authorized scam investigations. A sender initiates an Instagram Direct conversation with the participating professional account. The application records the signed event, sender identifier, message content, timestamps and attachment references. It can generate automated replies within a supervisor-approved case scope. It extracts potential investigative leads, links related indicators across conversations and generates profiles and exportable reports for human review. Automated findings require verification. Use consenting testers and synthetic content for review.

## Permission explanations

**instagram_basic** identifies the professional Instagram account linked to the selected SIDAZ Facebook Page. The application compares this account ID with the configured account before reporting a successful connection check. It does not need to read posts for the messaging workflow.

The connector reads only id and username from the configured Instagram account using the authorized Page token. It does not require pages_read_engagement for this check. Omit that permission from the Instagram justification.

**instagram_manage_messages** allows the app to receive user-initiated DMs by webhook and reply to the sender's Instagram-scoped ID. The connector filters other accounts, echoes and deletion notifications. A supervisor must authorize the channel before automated replies. The test uses a one-reply limit.

## Reviewer walkthrough and recording plan

1. Use an isolated review environment with a clean inbox, an authorized professional account and a separate consenting tester. Provide temporary reviewer credentials privately in Meta. Never record credentials, tokens or unrelated messages.
2. Show the selected Facebook Page and linked Instagram account. In Overview → Channel status, click Check for Instagram Direct. Show the linked account verification result.
3. As the investigator, create a synthetic case and request approval for Instagram with a short expiry and a one-message limit. Leave it pending.
4. From the tester account send “Hello, this is the SIDAZ messaging test.” Show the inbound message in Conversations and demonstrate that the app has not replied.
5. As a different supervisor, approve the request. Record receipt of the single response in the tester inbox and both direction indicators on the dashboard. Show the case audit history. Revoke any remaining test approval.
6. If delivery fails, record the failure for debugging and repeat with a fresh isolated case after fixing the cause. Do not present a simulated exchange as live evidence.

## Submission checklist

- Meta confirmed the app-level Instagram messages callback at https://api-production-041975f4.up.railway.app/webhooks/meta. The SIDAZ Page subscription and Instagram permissions have been verified. Keep INSTAGRAM_ACCOUNT_ID aligned with the selected account.
- Verify the app owner, actual permitted investigative use, data retention and deletion process, privacy policy, data processors including any external AI service, and any business verification requirements before making declarations.
- Complete the live walkthrough and attach the recording. Keep other pending permissions separate in the explanation. The existing Meta draft includes WhatsApp and other permissions that this recording does not demonstrate.
- A live tester round trip succeeded on 27 December 2026. This verifies the fixed acknowledgement path only. App Review and unrestricted messaging have not been verified.

## Isolated delivery check for operators

Use this check before the reviewer walkthrough. It exercises a fixed acknowledgement through the normal approval, guard, and Send API path. It does not test the language model.

1. Verify that the tester invitation has been accepted and that both the Page and Instagram account subscribe to messages. Use the Facebook identity linked to the sending Instagram account.
2. Send a new DM containing exactly `SIDAZ delivery test ABCD1234`, replacing the suffix with eight fresh uppercase ASCII letters or digits. This format reserves a separate conversation that a general channel approval cannot activate.
3. Check the deployment log for the Instagram webhook counters and the stored delivery test message ID. A signed empty webhook proves endpoint access only. If no real callback arrives, check Meta permissions and subscription delivery before changing the parser.
4. Confirm the marker and sender in the test conversation. As the investigator, create a test case, select it in the conversation and click Request test reply. Alternatively, POST to `/cases/{case_id}/approvals` with the Instagram `account_id` and the numeric `test_message_id` of the inbound DM. The server limits the scope to one reply and at most 15 minutes.
5. Have a separate supervisor review and approve that specific request in Approvals. Check the sender's inbox for “SIDAZ received your delivery test. This is an automated reply.” Check the delivery status and audit record as well. A failed send also consumes the test scope.

## Live test record

On 27 December 2026, Meta delivered the tester DM to the Railway webhook. SIDAZ stored inbound message #25 in [conversation #7](https://api-production-041975f4.up.railway.app/dashboard/#/conversations/7). The operator authorized demo supervisor approval #6 in case #5. SIDAZ sent automatic acknowledgement #26, recorded the Meta message ID, completed the conversation, and revoked the one-use approval. The sender’s Instagram inbox showed the exact acknowledgement. A subsequent webhook produced zero accepted messages. The conversation contained one inbound and one outbound message.
