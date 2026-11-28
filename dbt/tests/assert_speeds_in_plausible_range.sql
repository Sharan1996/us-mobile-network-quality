-- Fails if any county-quarter has an impossible average: negative, or faster than 5 Gbps mobile.
-- Catches unit mistakes (e.g. forgetting the kbps -> Mbps conversion).

select county_quarter_id, avg_download_mbps, avg_upload_mbps, avg_latency_ms
from {{ ref('fct_county_network_quality') }}
where avg_download_mbps <= 0 or avg_download_mbps > 5000
   or avg_upload_mbps   <  0 or avg_upload_mbps   > 5000
   or avg_latency_ms    <  0
