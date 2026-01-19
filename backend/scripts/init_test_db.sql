-- EduBuddy Test Database Setup
-- Creates a sample educational database with students, courses, and enrollments

-- Drop tables if they exist (for clean re-runs)
DROP TABLE IF EXISTS enrollments CASCADE;
DROP TABLE IF EXISTS grades CASCADE;
DROP TABLE IF EXISTS assignments CASCADE;
DROP TABLE IF EXISTS courses CASCADE;
DROP TABLE IF EXISTS instructors CASCADE;
DROP TABLE IF EXISTS students CASCADE;
DROP TABLE IF EXISTS departments CASCADE;

-- Departments
CREATE TABLE departments (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    code VARCHAR(10) UNIQUE NOT NULL,
    building VARCHAR(100),
    budget DECIMAL(12, 2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Instructors
CREATE TABLE instructors (
    id SERIAL PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    department_id INTEGER REFERENCES departments(id),
    hire_date DATE,
    salary DECIMAL(10, 2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Students
CREATE TABLE students (
    id SERIAL PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    date_of_birth DATE,
    enrollment_date DATE DEFAULT CURRENT_DATE,
    gpa DECIMAL(3, 2),
    major_department_id INTEGER REFERENCES departments(id),
    status VARCHAR(20) DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Courses
CREATE TABLE courses (
    id SERIAL PRIMARY KEY,
    code VARCHAR(20) UNIQUE NOT NULL,
    name VARCHAR(200) NOT NULL,
    description TEXT,
    credits INTEGER DEFAULT 3,
    department_id INTEGER REFERENCES departments(id),
    instructor_id INTEGER REFERENCES instructors(id),
    max_enrollment INTEGER DEFAULT 30,
    semester VARCHAR(20),
    year INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Enrollments
CREATE TABLE enrollments (
    id SERIAL PRIMARY KEY,
    student_id INTEGER REFERENCES students(id),
    course_id INTEGER REFERENCES courses(id),
    enrollment_date DATE DEFAULT CURRENT_DATE,
    status VARCHAR(20) DEFAULT 'enrolled',
    final_grade VARCHAR(2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(student_id, course_id)
);

-- Assignments
CREATE TABLE assignments (
    id SERIAL PRIMARY KEY,
    course_id INTEGER REFERENCES courses(id),
    title VARCHAR(200) NOT NULL,
    description TEXT,
    due_date DATE,
    max_points INTEGER DEFAULT 100,
    weight DECIMAL(5, 2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Grades
CREATE TABLE grades (
    id SERIAL PRIMARY KEY,
    student_id INTEGER REFERENCES students(id),
    assignment_id INTEGER REFERENCES assignments(id),
    points_earned DECIMAL(6, 2),
    submitted_at TIMESTAMP,
    graded_at TIMESTAMP,
    feedback TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(student_id, assignment_id)
);

-- Insert Departments
INSERT INTO departments (name, code, building, budget) VALUES
('Computer Science', 'CS', 'Engineering Hall', 2500000.00),
('Mathematics', 'MATH', 'Science Building', 1800000.00),
('Physics', 'PHYS', 'Science Building', 2200000.00),
('English', 'ENG', 'Humanities Hall', 1200000.00),
('Business', 'BUS', 'Business Center', 3000000.00),
('Psychology', 'PSY', 'Social Sciences', 1500000.00);

-- Insert Instructors
INSERT INTO instructors (first_name, last_name, email, department_id, hire_date, salary) VALUES
('John', 'Smith', 'john.smith@university.edu', 1, '2015-08-15', 95000.00),
('Sarah', 'Johnson', 'sarah.johnson@university.edu', 1, '2018-01-10', 85000.00),
('Michael', 'Brown', 'michael.brown@university.edu', 2, '2012-09-01', 92000.00),
('Emily', 'Davis', 'emily.davis@university.edu', 3, '2019-08-20', 88000.00),
('Robert', 'Wilson', 'robert.wilson@university.edu', 4, '2010-01-15', 78000.00),
('Jennifer', 'Taylor', 'jennifer.taylor@university.edu', 5, '2016-06-01', 105000.00),
('David', 'Anderson', 'david.anderson@university.edu', 6, '2017-08-15', 82000.00),
('Lisa', 'Martinez', 'lisa.martinez@university.edu', 1, '2020-01-10', 80000.00);

-- Insert Students
INSERT INTO students (first_name, last_name, email, date_of_birth, enrollment_date, gpa, major_department_id, status) VALUES
('Alice', 'Williams', 'alice.w@student.edu', '2002-03-15', '2022-09-01', 3.85, 1, 'active'),
('Bob', 'Jones', 'bob.j@student.edu', '2001-07-22', '2021-09-01', 3.42, 1, 'active'),
('Carol', 'Garcia', 'carol.g@student.edu', '2002-11-08', '2022-09-01', 3.91, 2, 'active'),
('Daniel', 'Miller', 'daniel.m@student.edu', '2000-05-30', '2020-09-01', 2.98, 3, 'active'),
('Emma', 'Rodriguez', 'emma.r@student.edu', '2003-01-14', '2023-09-01', 3.67, 1, 'active'),
('Frank', 'Lee', 'frank.l@student.edu', '2001-09-25', '2021-09-01', 3.15, 5, 'active'),
('Grace', 'Walker', 'grace.w@student.edu', '2002-04-18', '2022-09-01', 3.78, 4, 'active'),
('Henry', 'Hall', 'henry.h@student.edu', '2000-12-03', '2020-09-01', 2.65, 6, 'probation'),
('Ivy', 'Allen', 'ivy.a@student.edu', '2001-06-27', '2021-09-01', 3.55, 2, 'active'),
('Jack', 'Young', 'jack.y@student.edu', '2002-08-11', '2022-09-01', 3.22, 1, 'active'),
('Karen', 'King', 'karen.k@student.edu', '2003-02-19', '2023-09-01', 3.88, 3, 'active'),
('Leo', 'Wright', 'leo.w@student.edu', '2001-10-05', '2021-09-01', 3.01, 5, 'active'),
('Maria', 'Lopez', 'maria.l@student.edu', '2002-07-14', '2022-09-01', 3.72, 1, 'active'),
('Nathan', 'Hill', 'nathan.h@student.edu', '2000-04-22', '2020-09-01', 2.88, 4, 'graduated'),
('Olivia', 'Scott', 'olivia.s@student.edu', '2001-11-30', '2021-09-01', 3.95, 2, 'active'),
('Peter', 'Green', 'peter.g@student.edu', '2002-09-08', '2022-09-01', 3.33, 6, 'active'),
('Quinn', 'Adams', 'quinn.a@student.edu', '2003-03-25', '2023-09-01', 3.60, 1, 'active'),
('Rachel', 'Baker', 'rachel.b@student.edu', '2001-01-17', '2021-09-01', 3.45, 3, 'active'),
('Sam', 'Nelson', 'sam.n@student.edu', '2002-06-09', '2022-09-01', 3.18, 5, 'active'),
('Tina', 'Carter', 'tina.c@student.edu', '2000-08-28', '2020-09-01', 3.82, 1, 'active');

-- Insert Courses
INSERT INTO courses (code, name, description, credits, department_id, instructor_id, max_enrollment, semester, year) VALUES
('CS101', 'Introduction to Programming', 'Fundamentals of programming using Python', 3, 1, 1, 35, 'Fall', 2024),
('CS201', 'Data Structures', 'Arrays, linked lists, trees, and graphs', 4, 1, 1, 30, 'Fall', 2024),
('CS301', 'Algorithms', 'Algorithm design and analysis', 4, 1, 2, 25, 'Fall', 2024),
('CS401', 'Machine Learning', 'Introduction to ML algorithms', 3, 1, 8, 20, 'Fall', 2024),
('MATH101', 'Calculus I', 'Limits, derivatives, and integrals', 4, 2, 3, 40, 'Fall', 2024),
('MATH201', 'Linear Algebra', 'Vectors, matrices, and transformations', 3, 2, 3, 35, 'Fall', 2024),
('PHYS101', 'Physics I', 'Mechanics and thermodynamics', 4, 3, 4, 35, 'Fall', 2024),
('PHYS201', 'Physics II', 'Electricity and magnetism', 4, 3, 4, 30, 'Fall', 2024),
('ENG101', 'English Composition', 'Academic writing fundamentals', 3, 4, 5, 25, 'Fall', 2024),
('BUS101', 'Introduction to Business', 'Business fundamentals and management', 3, 5, 6, 45, 'Fall', 2024),
('BUS201', 'Marketing Principles', 'Marketing strategies and consumer behavior', 3, 5, 6, 40, 'Fall', 2024),
('PSY101', 'Introduction to Psychology', 'Human behavior and mental processes', 3, 6, 7, 50, 'Fall', 2024);

-- Insert Enrollments
INSERT INTO enrollments (student_id, course_id, enrollment_date, status, final_grade) VALUES
-- Alice (CS major) - enrolled in CS and support courses
(1, 1, '2024-08-20', 'completed', 'A'),
(1, 2, '2024-08-20', 'enrolled', NULL),
(1, 5, '2024-08-20', 'completed', 'A-'),
(1, 6, '2024-08-20', 'enrolled', NULL),
-- Bob (CS major)
(2, 2, '2024-08-20', 'enrolled', NULL),
(2, 3, '2024-08-20', 'enrolled', NULL),
(2, 6, '2024-08-20', 'completed', 'B+'),
-- Carol (Math major)
(3, 5, '2024-08-20', 'completed', 'A'),
(3, 6, '2024-08-20', 'enrolled', NULL),
(3, 1, '2024-08-20', 'completed', 'A'),
-- Daniel (Physics major)
(4, 7, '2024-08-20', 'enrolled', NULL),
(4, 8, '2024-08-20', 'enrolled', NULL),
(4, 5, '2024-08-20', 'completed', 'C+'),
-- Emma (CS major - freshman)
(5, 1, '2024-08-20', 'enrolled', NULL),
(5, 5, '2024-08-20', 'enrolled', NULL),
(5, 9, '2024-08-20', 'enrolled', NULL),
-- Frank (Business major)
(6, 10, '2024-08-20', 'completed', 'B'),
(6, 11, '2024-08-20', 'enrolled', NULL),
(6, 9, '2024-08-20', 'completed', 'B+'),
-- Grace (English major)
(7, 9, '2024-08-20', 'enrolled', NULL),
(7, 12, '2024-08-20', 'enrolled', NULL),
-- Henry (Psychology major - probation)
(8, 12, '2024-08-20', 'enrolled', NULL),
(8, 9, '2024-08-20', 'completed', 'C-'),
-- Ivy (Math major)
(9, 5, '2024-08-20', 'completed', 'A-'),
(9, 6, '2024-08-20', 'enrolled', NULL),
(9, 7, '2024-08-20', 'enrolled', NULL),
-- Jack (CS major)
(10, 1, '2024-08-20', 'enrolled', NULL),
(10, 2, '2024-08-20', 'enrolled', NULL),
(10, 5, '2024-08-20', 'enrolled', NULL),
-- Karen (Physics major - freshman)
(11, 7, '2024-08-20', 'enrolled', NULL),
(11, 5, '2024-08-20', 'enrolled', NULL),
(11, 1, '2024-08-20', 'enrolled', NULL),
-- Leo (Business major)
(12, 10, '2024-08-20', 'enrolled', NULL),
(12, 11, '2024-08-20', 'enrolled', NULL),
-- Maria (CS major)
(13, 1, '2024-08-20', 'completed', 'A-'),
(13, 2, '2024-08-20', 'enrolled', NULL),
(13, 4, '2024-08-20', 'enrolled', NULL),
-- Olivia (Math major)
(15, 5, '2024-08-20', 'completed', 'A'),
(15, 6, '2024-08-20', 'enrolled', NULL),
(15, 3, '2024-08-20', 'enrolled', NULL),
-- Peter (Psychology major)
(16, 12, '2024-08-20', 'enrolled', NULL),
(16, 9, '2024-08-20', 'enrolled', NULL),
-- Quinn (CS major - freshman)
(17, 1, '2024-08-20', 'enrolled', NULL),
(17, 5, '2024-08-20', 'enrolled', NULL),
-- Rachel (Physics major)
(18, 7, '2024-08-20', 'enrolled', NULL),
(18, 8, '2024-08-20', 'enrolled', NULL),
(18, 6, '2024-08-20', 'enrolled', NULL),
-- Sam (Business major)
(19, 10, '2024-08-20', 'enrolled', NULL),
(19, 11, '2024-08-20', 'enrolled', NULL),
(19, 9, '2024-08-20', 'enrolled', NULL),
-- Tina (CS major - senior)
(20, 3, '2024-08-20', 'enrolled', NULL),
(20, 4, '2024-08-20', 'enrolled', NULL);

-- Insert Assignments
INSERT INTO assignments (course_id, title, description, due_date, max_points, weight) VALUES
-- CS101 assignments
(1, 'Hello World Program', 'Write your first Python program', '2024-09-15', 100, 5.00),
(1, 'Variables and Types', 'Practice with different data types', '2024-09-30', 100, 10.00),
(1, 'Control Flow', 'If statements and loops', '2024-10-15', 100, 15.00),
(1, 'Functions', 'Create reusable functions', '2024-11-01', 100, 15.00),
(1, 'Final Project', 'Build a complete application', '2024-12-10', 200, 25.00),
-- CS201 assignments
(2, 'Array Operations', 'Implement array algorithms', '2024-09-20', 100, 10.00),
(2, 'Linked Lists', 'Build a linked list implementation', '2024-10-10', 100, 15.00),
(2, 'Trees', 'Binary tree operations', '2024-11-05', 100, 20.00),
(2, 'Graphs', 'Graph traversal algorithms', '2024-11-25', 100, 20.00),
-- MATH101 assignments
(5, 'Limits Practice', 'Calculate various limits', '2024-09-25', 50, 10.00),
(5, 'Derivatives', 'Derivative calculations', '2024-10-20', 50, 15.00),
(5, 'Integrals', 'Integration practice', '2024-11-15', 50, 20.00),
(5, 'Midterm Exam', 'Comprehensive midterm', '2024-10-25', 100, 25.00),
-- PHYS101 assignments
(7, 'Kinematics Lab', 'Motion experiments', '2024-09-30', 100, 10.00),
(7, 'Forces Problem Set', 'Newton''s laws problems', '2024-10-20', 100, 15.00),
(7, 'Energy Conservation', 'Energy problems', '2024-11-10', 100, 15.00);

-- Insert Grades
INSERT INTO grades (student_id, assignment_id, points_earned, submitted_at, graded_at, feedback) VALUES
-- Alice's grades in CS101
(1, 1, 98, '2024-09-14 23:45:00', '2024-09-16 10:00:00', 'Excellent work!'),
(1, 2, 95, '2024-09-29 20:30:00', '2024-10-01 14:00:00', 'Great understanding of types'),
(1, 3, 92, '2024-10-14 22:00:00', '2024-10-16 09:00:00', 'Good use of loops'),
(1, 4, 96, '2024-10-31 18:00:00', '2024-11-02 11:00:00', 'Well-structured functions'),
-- Alice's grades in MATH101
(1, 10, 45, '2024-09-24 15:00:00', '2024-09-26 10:00:00', 'Good work'),
(1, 11, 47, '2024-10-19 14:30:00', '2024-10-21 09:00:00', 'Excellent'),
-- Bob's grades in MATH201
(2, 6, 85, '2024-09-19 21:00:00', '2024-09-21 10:00:00', 'Good implementation'),
(2, 7, 78, '2024-10-09 23:00:00', '2024-10-11 14:00:00', 'Some edge cases missed'),
-- Carol's grades in MATH101
(3, 10, 50, '2024-09-24 12:00:00', '2024-09-26 10:00:00', 'Perfect!'),
(3, 11, 49, '2024-10-19 11:00:00', '2024-10-21 09:00:00', 'Excellent work'),
(3, 12, 48, '2024-11-14 10:00:00', '2024-11-16 09:00:00', 'Great understanding'),
(3, 13, 95, '2024-10-25 10:00:00', '2024-10-27 15:00:00', 'Outstanding exam'),
-- Carol's grades in CS101
(3, 1, 100, '2024-09-14 10:00:00', '2024-09-16 10:00:00', 'Perfect!'),
(3, 2, 98, '2024-09-29 09:00:00', '2024-10-01 14:00:00', 'Excellent'),
-- Daniel's grades in MATH101
(4, 10, 35, '2024-09-25 23:55:00', '2024-09-26 10:00:00', 'Late submission, review limits'),
(4, 11, 38, '2024-10-20 23:50:00', '2024-10-21 09:00:00', 'Needs more practice'),
-- Emma's grades in CS101
(5, 1, 88, '2024-09-15 08:00:00', '2024-09-16 10:00:00', 'Good start!'),
(5, 2, 90, '2024-09-30 07:00:00', '2024-10-01 14:00:00', 'Improving nicely'),
-- Maria's grades in CS101
(13, 1, 94, '2024-09-14 20:00:00', '2024-09-16 10:00:00', 'Very good'),
(13, 2, 91, '2024-09-29 19:00:00', '2024-10-01 14:00:00', 'Solid work'),
(13, 3, 89, '2024-10-14 21:00:00', '2024-10-16 09:00:00', 'Good progress'),
-- Olivia's grades in MATH101
(15, 10, 50, '2024-09-24 08:00:00', '2024-09-26 10:00:00', 'Perfect score!'),
(15, 11, 50, '2024-10-19 09:00:00', '2024-10-21 09:00:00', 'Excellent as always'),
(15, 12, 49, '2024-11-14 08:30:00', '2024-11-16 09:00:00', 'Outstanding'),
(15, 13, 100, '2024-10-25 09:00:00', '2024-10-27 15:00:00', 'Perfect exam!');

-- Create useful indexes
CREATE INDEX idx_students_department ON students(major_department_id);
CREATE INDEX idx_students_status ON students(status);
CREATE INDEX idx_courses_department ON courses(department_id);
CREATE INDEX idx_courses_semester ON courses(semester, year);
CREATE INDEX idx_enrollments_student ON enrollments(student_id);
CREATE INDEX idx_enrollments_course ON enrollments(course_id);
CREATE INDEX idx_grades_student ON grades(student_id);
CREATE INDEX idx_grades_assignment ON grades(assignment_id);

-- Create a view for easy student performance lookup
CREATE OR REPLACE VIEW student_performance AS
SELECT
    s.id AS student_id,
    s.first_name || ' ' || s.last_name AS student_name,
    d.name AS major,
    s.gpa,
    COUNT(DISTINCT e.course_id) AS courses_enrolled,
    COUNT(DISTINCT CASE WHEN e.status = 'completed' THEN e.course_id END) AS courses_completed,
    AVG(g.points_earned / a.max_points * 100) AS avg_assignment_score
FROM students s
LEFT JOIN departments d ON s.major_department_id = d.id
LEFT JOIN enrollments e ON s.id = e.student_id
LEFT JOIN grades g ON s.id = g.student_id
LEFT JOIN assignments a ON g.assignment_id = a.id
GROUP BY s.id, s.first_name, s.last_name, d.name, s.gpa;

-- Create a view for course statistics
CREATE OR REPLACE VIEW course_statistics AS
SELECT
    c.code,
    c.name AS course_name,
    i.first_name || ' ' || i.last_name AS instructor,
    d.name AS department,
    COUNT(DISTINCT e.student_id) AS enrolled_students,
    c.max_enrollment,
    ROUND(COUNT(DISTINCT e.student_id)::numeric / c.max_enrollment * 100, 1) AS fill_rate
FROM courses c
LEFT JOIN instructors i ON c.instructor_id = i.id
LEFT JOIN departments d ON c.department_id = d.id
LEFT JOIN enrollments e ON c.id = e.course_id AND e.status = 'enrolled'
GROUP BY c.id, c.code, c.name, i.first_name, i.last_name, d.name, c.max_enrollment;

GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO PUBLIC;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO PUBLIC;

-- Summary
SELECT 'Database initialized successfully!' AS status;
SELECT 'Departments: ' || COUNT(*) FROM departments;
SELECT 'Instructors: ' || COUNT(*) FROM instructors;
SELECT 'Students: ' || COUNT(*) FROM students;
SELECT 'Courses: ' || COUNT(*) FROM courses;
SELECT 'Enrollments: ' || COUNT(*) FROM enrollments;
SELECT 'Assignments: ' || COUNT(*) FROM assignments;
SELECT 'Grades: ' || COUNT(*) FROM grades;
