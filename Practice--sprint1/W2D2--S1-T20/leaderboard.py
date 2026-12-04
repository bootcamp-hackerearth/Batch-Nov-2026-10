from collections import namedtuple

# Create a namedtuple structure
Player = namedtuple("Player", ["name", "score"])

# Store player records
players = [
    Player("Arun", 85),
    Player("Bala", 95),
    Player("Chris", 78),
    Player("David", 92),
    Player("Ethan", 88)
]

# Sort players by score in descending order
leaderboard = sorted(
    players,
    key=lambda player: player.score,
    reverse=True
)

# Display leaderboard
print("CODING COMPETITION LEADERBOARD")
print("------------------------------")

for position, player in enumerate(leaderboard, start=1):
    print(f"{position}. {player.name} - {player.score}")