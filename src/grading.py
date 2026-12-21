def is_correct(q, answer):
    if isinstance(q.correct_answer, list):
        return isinstance(answer, list) and set(answer) == set(q.correct_answer)
    return answer == q.correct_answer


def grade(questions, answers):
    correct = sum(is_correct(q, answers.get(q.id)) for q in questions)
    return correct, len(questions), 100 * correct / len(questions) if questions else 0
