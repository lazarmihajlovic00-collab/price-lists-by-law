-- A sudden jump means that the parser no longer understands somebody's file.
{{ config(severity='warn') }}

select scorecard.public_name, scorecard.quarantined_rows, scorecard.published_rows
from {{ ref('mart_chain_scorecard') }} as scorecard
where scorecard.quarantined_rows > 0.05 * scorecard.published_rows
