import random

secret_number = random.randint(1, 20)
attempts = 0

print("I'm thinking of a number between 1 and 20.")

while True:
    guess_input = input("Enter your guess: ").strip()

    if not guess_input.isdigit():
        print("Please enter a valid whole number.")
        continue

    guess = int(guess_input)
    attempts += 1

    if guess < secret_number:
        print("Too low! Try again.")
    elif guess > secret_number:
        print("Too high! Try again.")
    else:
        word = "attempt" if attempts == 1 else "attempts"
        print(f"Correct! You guessed {secret_number} in {attempts} {word}.")
        break