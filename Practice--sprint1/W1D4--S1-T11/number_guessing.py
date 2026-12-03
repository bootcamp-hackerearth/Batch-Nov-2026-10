# Number Guessing Game

secret_number = 7
attempts = 0

print("Welcome to the Number Guessing Game!")
print("Guess a number between 1 and 10.")

while True:

    guess = int(input("Enter your guess: "))
    attempts = attempts + 1

    if guess == secret_number:
        print("Correct! You guessed the number.")
        print("Total attempts:", attempts)
        break

    elif guess < secret_number:
        print("Too low! Try again.")

    else:
        print("Too high! Try again.")