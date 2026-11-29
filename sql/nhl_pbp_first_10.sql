SELECT
	"game_id", 
	"game_date", 
	"game_period",
	"event_type",
	"event_team",
	"coords_x",
	"coords_y" 
FROM raw.raw_pbp_20242025 
ORDER BY game_id ASC, event_index ASC 
LIMIT 10;
