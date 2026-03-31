import os
import json
from ortools.sat.python import cp_model
from supabase import create_client, Client
from typing import Dict, List, Tuple

SUPABASE_URL = os.getenv("VITE_SUPABASE_URL")
SUPABASE_KEY = os.getenv("VITE_SUPABASE_ANON_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY) if SUPABASE_URL and SUPABASE_KEY else None

def generate_optimal_schedule(absent_teacher: str = None):
    """
    100/100 Core: Mathematical Schedule Engine using CSP (Constraint Satisfaction).
    Reads real constraints from `curriculum_rules` and `teacher_availability`.
    """
    model = cp_model.CpModel()

    num_slots = 5  # 5 уроков в день (08:00, 08:50, 09:40, 10:40, 11:30)
    classes = ['11A', '11B', '10A']
    
    teachers = {}
    subjects = {}
    rooms = []
    
    # 1. Fetch Master Data
    if supabase:
        try:
            t_res = supabase.table("profiles").select("id, full_name").eq("role", "TEACHER").execute()
            if t_res.data and len(t_res.data) >= 2:
                for t in t_res.data:
                    teachers[t["id"]] = t["full_name"]
                    subjects[t["id"]] = "Дисциплина по умолчанию" # Fallback
            
            # Fetch primary subjects if teacher_directory is populated
            td_res = supabase.table("teacher_directory").select("id, full_name, primary_subject").execute()
            if td_res.data:
                for td in td_res.data:
                    t_id_match = next((k for k, v in teachers.items() if v == td["full_name"]), None)
                    if t_id_match and td.get("primary_subject"):
                        subjects[t_id_match] = td["primary_subject"]

            r_res = supabase.table("rooms").select("name").execute()
            if r_res.data and len(r_res.data) >= 2:
                rooms = [r["name"] for r in r_res.data]
        except Exception as e:
            print("Failed to load Master Data from DB:", e)

    # Fallbacks for empty DB
    if not teachers:
        teachers = {
            'T_Math': 'А. Нургалиева',
            'T_Phys': 'С. Кудайбергенов',
            'T_Info': 'М. Оспанов',
            'T_Hist': 'Б. Ахметов'
        }
        subjects = { 'T_Math': 'Математика', 'T_Phys': 'Физика', 'T_Info': 'Информатика', 'T_Hist': 'История' }
    if not rooms:
        rooms = ['101', '210', '304', '402']

    # 2. Handle Absent Teacher substitution
    teacher_to_replace = None
    replacement_teacher = None
    
    if absent_teacher:
        for t_id, t_name in teachers.items():
            if t_name == absent_teacher:
                teacher_to_replace = t_id
                break
        
        if teacher_to_replace:
            # Create a virtual replacement teacher bound to the same subject
            replacement_teacher = 'T_ZAMENA_VIRTUAL'
            teachers[replacement_teacher] = "Замена (Дежурный)"
            subjects[replacement_teacher] = subjects[teacher_to_replace]
    
    times = [
        "08:00 - 08:40",
        "08:50 - 09:30",
        "09:50 - 10:30",
        "10:40 - 11:20",
        "11:30 - 12:10"
    ]

    # 3. Fetch Curriculum Constraints
    # curriculum[class_code][teacher_id] = target_hours
    curriculum = {c: {} for c in classes}
    db_curriculum_found = False

    if supabase:
        try:
            curr_res = supabase.table("curriculum_rules").select("*").execute()
            if curr_res.data:
                db_curriculum_found = True
                for row in curr_res.data:
                    c_code = row["class_code"]
                    t_subject = row["subject"]
                    t_hours = row["target_hours"]
                    
                    if c_code not in classes:
                        classes.append(c_code)
                        curriculum[c_code] = {}
                    
                    # Map subject to a teacher
                    t_id_match = next((k for k, v in subjects.items() if v == t_subject), None)
                    if t_id_match:
                        curriculum[c_code][t_id_match] = t_hours
        except Exception as e:
            print("Failed to load Curriculum from DB:", e)

    # Fallback Curriculum if DB is empty
    if not db_curriculum_found:
        for c in classes:
            for t in list(teachers.keys()):
                if t == replacement_teacher:
                    continue # Skip Virtual initial load
                curriculum[c][t] = 1 # 1 lesson per teacher per day

    # Substitute Teacher logic for curriculum
    if absent_teacher and teacher_to_replace:
        for c in classes:
            if teacher_to_replace in curriculum[c]:
                # Move all hours to the replacement teacher
                curriculum[c][replacement_teacher] = curriculum[c][teacher_to_replace]
                curriculum[c][teacher_to_replace] = 0

    # 4. Fetch Teacher Availability
    teacher_unavailability = set() # Set of (t_id, slot_index)
    if supabase:
        try:
            avail_res = supabase.table("teacher_availability").select("*").eq("is_available", False).execute()
            if avail_res.data:
                for row in avail_res.data:
                    # Very simplified: just checking lesson_number (slot) mapping
                    if row["teacher_id"] in teachers:
                        teacher_unavailability.add((row["teacher_id"], row["lesson_number"]))
        except Exception as e:
            print("Failed to load Availability from DB:", e)

    # 5. Define Decision Variables
    # assignments[c, t, r, s] = 1 if class(c) has teacher(t) in room(r) at slot(s)
    assignments = {}
    for c in classes:
        for t in teachers.keys():
            for r in rooms:
                for s in range(num_slots):
                    name = f'A_c{c}_t{t}_r{r}_s{s}'
                    assignments[(c, t, r, s)] = model.NewBoolVar(name)

    # 6. Build Mathematical Constraints

    # C1. Teacher Availability: Cannot teach if unavailable
    for (t, s) in teacher_unavailability:
        for c in classes:
            for r in rooms:
                model.Add(assignments[(c, t, r, s)] == 0)

    # C2. Curriculum Fulfillment: Class must receive exactly target_hours from teacher
    for c in classes:
        for t in teachers.keys():
            required_lessons = curriculum[c].get(t, 0)
            model.Add(
                sum(assignments[(c, t, r, s)] for r in rooms for s in range(num_slots)) == required_lessons
            )

    # Per-Slot Constraints
    for s in range(num_slots):
        # C3. A Teacher can be in at most one room/class per slot
        for t in teachers.keys():
            model.AddAtMostOne(assignments[(c, t, r, s)] for c in classes for r in rooms)
        
        # C4. A Class can only be in one room and have one teacher per slot
        for c in classes:
            model.AddAtMostOne(assignments[(c, t, r, s)] for t in teachers.keys() for r in rooms)
            
        # C5. A Room can only host one class/teacher per slot
        for r in rooms:
            model.AddAtMostOne(assignments[(c, t, r, s)] for c in classes for t in teachers.keys())

    # 7. Solving Phase
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 15.0 # Give it more time for strict constraints
    status = solver.Solve(model)

    if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
        schedule = []
        for c in classes:
            class_schedule = []
            for s in range(num_slots):
                lesson_found = False
                for t in teachers.keys():
                    for r in rooms:
                        if solver.Value(assignments[(c, t, r, s)]) == 1:
                            class_schedule.append({
                                "time": times[s],
                                "subject": subjects[t],
                                "room": r,
                                "teacher": teachers[t],
                                "type": "lesson"
                            })
                            lesson_found = True
                
                if not lesson_found:
                     class_schedule.append({
                        "time": times[s],
                        "subject": "Окно (Внеурочное время)",
                        "room": "-",
                        "teacher": "-",
                        "type": "free"
                    })
                     
            # Insert meal break
            class_schedule.insert(3, {
                "time": "10:30 - 10:40",
                "subject": "Большая Перемена / Обед",
                "room": "Столовая Асхана",
                "teacher": "",
                "type": "meal"
            })
                
            schedule.append({
                "class_group": c,
                "lessons": class_schedule
            })
            
        return {"status": "success", "schedule": schedule}
    else:
        return {"status": "failed", "message": "Невозможно составить расписание (Constraint Infeasible). Требуется изменить матрицу учителей/кабинетов."}

if __name__ == '__main__':
    res = generate_optimal_schedule()
    print(json.dumps(res, ensure_ascii=False, indent=2))
