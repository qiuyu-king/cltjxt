CREATE DATABASE IF NOT EXISTS car_recommendation_bs DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE car_recommendation_bs;

CREATE TABLE IF NOT EXISTS user (
    id INT PRIMARY KEY AUTO_INCREMENT,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    email VARCHAR(100),
    age TINYINT,
    gender ENUM('M','F','O'),
    budget_min INT,
    budget_max INT,
    preferred_fuel VARCHAR(20),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS car (
    id INT PRIMARY KEY AUTO_INCREMENT,
    external_model_id BIGINT UNIQUE,
    brand VARCHAR(50) NOT NULL,
    series VARCHAR(80),
    model VARCHAR(120) NOT NULL,
    price_guide DECIMAL(10,2),
    price_min DECIMAL(10,2),
    fuel_type VARCHAR(20),
    displacement VARCHAR(50),
    max_power INT,
    max_torque INT,
    electric_range INT DEFAULT 0,
    length INT,
    width INT,
    height INT,
    wheelbase INT,
    seats TINYINT,
    level VARCHAR(50),
    gearbox VARCHAR(50),
    drive_type VARCHAR(50),
    safety_score TINYINT DEFAULT 7,
    image_url VARCHAR(255),
    feature_json JSON NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_car_brand (brand),
    INDEX idx_car_fuel_type (fuel_type),
    INDEX idx_car_price_guide (price_guide),
    INDEX idx_car_series (series),
    INDEX idx_car_model (model)
);

CREATE TABLE IF NOT EXISTS behavior (
    id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT NOT NULL,
    car_id INT NOT NULL,
    behavior_type ENUM('view','favorite','compare','search') NOT NULL,
    weight DECIMAL(5,2) DEFAULT 1.0,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_behavior_user_id (user_id),
    INDEX idx_behavior_car_id (car_id),
    INDEX idx_behavior_time (timestamp),
    CONSTRAINT fk_behavior_user FOREIGN KEY (user_id) REFERENCES user(id),
    CONSTRAINT fk_behavior_car FOREIGN KEY (car_id) REFERENCES car(id)
);

CREATE TABLE IF NOT EXISTS car_similarity (
    id INT PRIMARY KEY AUTO_INCREMENT,
    car_id_1 INT NOT NULL,
    car_id_2 INT NOT NULL,
    similarity DECIMAL(8,5) NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_similarity_car1 (car_id_1),
    INDEX idx_similarity_car2 (car_id_2),
    INDEX idx_similarity_score (similarity),
    CONSTRAINT fk_similarity_car1 FOREIGN KEY (car_id_1) REFERENCES car(id),
    CONSTRAINT fk_similarity_car2 FOREIGN KEY (car_id_2) REFERENCES car(id)
);

CREATE TABLE IF NOT EXISTS hot_cars (
    id INT PRIMARY KEY,
    rank_score DECIMAL(10,4) NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_hot_car FOREIGN KEY (id) REFERENCES car(id)
);
