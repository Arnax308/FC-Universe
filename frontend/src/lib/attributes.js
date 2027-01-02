// What EA rates a player on, in the six groups (and the goalkeeping one) the game shows them in
export const GROUPS = [
  { title: 'Pace', color: 'cyan', keys: [['acceleration', 'Acceleration'], ['sprint_speed', 'Sprint speed']] },
  { title: 'Shooting', color: 'derby', keys: [['positioning', 'Positioning'], ['finishing', 'Finishing'], ['shot_power', 'Shot power'], ['long_shots', 'Long shots'], ['volleys', 'Volleys'], ['penalties', 'Penalties']] },
  { title: 'Passing', color: 'pitch', keys: [['vision', 'Vision'], ['crossing', 'Crossing'], ['free_kick_accuracy', 'FK accuracy'], ['short_passing', 'Short passing'], ['long_passing', 'Long passing'], ['curve', 'Curve']] },
  { title: 'Dribbling', color: 'flood', keys: [['agility', 'Agility'], ['balance', 'Balance'], ['reactions', 'Reactions'], ['ball_control', 'Ball control'], ['dribbling', 'Dribbling'], ['composure', 'Composure']] },
  { title: 'Defending', color: 'violet', keys: [['interceptions', 'Interceptions'], ['heading_accuracy', 'Heading'], ['defensive_awareness', 'Def. awareness'], ['standing_tackle', 'Stand tackle'], ['sliding_tackle', 'Slide tackle']] },
  { title: 'Physical', color: 'tangerine', keys: [['jumping', 'Jumping'], ['stamina', 'Stamina'], ['strength', 'Strength'], ['aggression', 'Aggression']] },
]
export const GK_GROUP = { title: 'Goalkeeping', color: 'flood', keys: [['gk_diving', 'Diving'], ['gk_handling', 'Handling'], ['gk_kicking', 'Kicking'], ['gk_positioning', 'Positioning'], ['gk_reflexes', 'Reflexes']] }

/** A player's average over one group's attributes */
export const avg = (p, keys) => {
  const vals = keys.map(([k]) => p[k]).filter((v) => v !== null && v !== undefined)
  return vals.length ? Math.round(vals.reduce((a, b) => a + b, 0) / vals.length) : 0
}
