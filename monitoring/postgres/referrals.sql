-- Run against the backend database after the referral migrations.
BEGIN;

-- Match participant.services.referred_count. Expose referrer names only for
-- credited referrals, without granting access to the profile name columns.
CREATE OR REPLACE VIEW public.grafana_referral_counts AS
WITH referral_counts AS (
    SELECT payment.referrer_id, plan.event_id, count(DISTINCT payment.participant_id) AS count
    FROM public.payment_paymentrequest payment
    JOIN public.payment_paymentrequest_plans payment_plan ON payment_plan.paymentrequest_id = payment.id
    JOIN public.participant_participationplan plan ON plan.id = payment_plan.participationplan_id
    WHERE payment.status = 'paid' AND payment.referrer_id IS NOT NULL
    GROUP BY payment.referrer_id, plan.event_id
)
SELECT counts.event_id,
       NULLIF(btrim(concat_ws(' ', btrim(info.first_name), btrim(info.last_name))), '') AS name,
       referrer.referral_code,
       counts.count
FROM referral_counts counts
JOIN public.participant_participant referrer ON referrer.id = counts.referrer_id
LEFT JOIN public.participant_participantinfo info ON info.id = referrer.info_id
WHERE referrer.referral_code IS NOT NULL AND referrer.referral_code <> '';

REVOKE ALL ON public.grafana_referral_counts FROM PUBLIC;
GRANT SELECT ON public.grafana_referral_counts TO grafana_reader;

COMMIT;
