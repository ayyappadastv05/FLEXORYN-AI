"""Plain, cautious recovery guidance from what the client entered. General wellness only, never medical advice."""
RED_FLAGS = ['chest pain', 'dizzy', 'dizziness', 'faint', 'blackout', 'shortness of breath', 'numb', 'sharp pain', 'heart']


def guidance_for(record, previous=()):
    notes = (record.notes or '').lower()
    if any(w in notes for w in RED_FLAGS):
        return {'level': 'stop', 'message': 'You mentioned symptoms that should not be trained through. Please stop exercising and speak to a doctor before your next session.'}
    tired_streak = record.fatigue >= 4 and all(p.fatigue >= 4 for p in list(previous)[:2]) and len(list(previous)[:2]) == 2
    if tired_streak:
        return {'level': 'rest', 'message': 'You have felt very tired for three days in a row. Take a rest day, focus on sleep and food, and tell your trainer how you are doing.'}
    if record.sleep_hours < 6 or record.fatigue >= 4 or record.soreness >= 4:
        return {'level': 'easy', 'message': 'Go easier today: a lighter session, a walk or gentle mobility work. Aim for 7 to 9 hours of sleep tonight.'}
    if record.sleep_hours >= 7 and record.fatigue <= 2 and record.soreness <= 2:
        return {'level': 'go', 'message': 'You look well recovered. A normal session is fine. Warm up properly and keep drinking water.'}
    return {'level': 'normal', 'message': 'Train as planned and listen to your body. Reduce the load if something feels wrong.'}
