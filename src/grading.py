def grade(questions, answers):
    correct = sum(answers.get(q.id) == q.correct_answer for q in questions)
    return correct, len(questions), 100 * correct / len(questions) if questions else 0
