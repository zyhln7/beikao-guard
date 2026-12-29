-- =====================================================================
-- 《面向考公考研群体的压力画像与心理预警系统的设计与实现》数据库脚本
-- 文件路径：docs/database.sql
-- 兼容版本：MySQL 5.7.27+ / MySQL 8.0.x（统一 utf8mb4 / utf8mb4_unicode_ci）
-- 编写规范：表名与字段名使用小写蛇形命名（snake_case），全表全字段中文 COMMENT
-- 审计字段：业务表统一包含 id、created_at、updated_at、is_deleted
-- 演示密码说明：所有预置测试账号的明文演示密码均为 123456（仅限本地演示，生产环境请立即修改）
--              密码存储采用单向加盐 pbkdf2_sha256（100000 次迭代，每账号独立随机盐）
-- 免责声明：量表评分、画像标签与预警等级仅用于备考心理状态自我觉察与支持性疏导，
--          不能替代正规医疗机构的精神心理诊断。
-- =====================================================================

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

CREATE DATABASE IF NOT EXISTS `exam_stress_guard`
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `exam_stress_guard`;

-- =====================================================================
-- 一、清理旧表（按依赖逆序删除，支持重复执行初始化）
-- =====================================================================
DROP TABLE IF EXISTS `scoring_model_config`;
DROP TABLE IF EXISTS `audit_log`;
DROP TABLE IF EXISTS `notification_message`;
DROP TABLE IF EXISTS `resource_practice_log`;
DROP TABLE IF EXISTS `resource_item`;
DROP TABLE IF EXISTS `crisis_referral`;
DROP TABLE IF EXISTS `intervention_record`;
DROP TABLE IF EXISTS `appointment_record`;
DROP TABLE IF EXISTS `counselor_schedule`;
DROP TABLE IF EXISTS `warning_ticket`;
DROP TABLE IF EXISTS `warning_rule`;
DROP TABLE IF EXISTS `user_stress_profile`;
DROP TABLE IF EXISTS `stress_tag`;
DROP TABLE IF EXISTS `study_sleep_log`;
DROP TABLE IF EXISTS `daily_checkin`;
DROP TABLE IF EXISTS `assessment_record`;
DROP TABLE IF EXISTS `scale_norm_rule`;
DROP TABLE IF EXISTS `scale_question`;
DROP TABLE IF EXISTS `scale_info`;
DROP TABLE IF EXISTS `sys_role_permission`;
DROP TABLE IF EXISTS `sys_user_role`;
DROP TABLE IF EXISTS `sys_permission`;
DROP TABLE IF EXISTS `sys_role`;
DROP TABLE IF EXISTS `sys_user`;

-- =====================================================================
-- 二、用户与 RBAC 权限管理域
-- =====================================================================

CREATE TABLE `sys_user` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `username` VARCHAR(64) NOT NULL COMMENT '登录账号（唯一）',
  `password_hash` VARCHAR(255) NOT NULL COMMENT '密码单向加盐哈希值（支持 pbkdf2_sha256 / bcrypt）',
  `real_name` VARCHAR(64) NOT NULL COMMENT '真实姓名（接口展示按规则脱敏，如 张*）',
  `nickname` VARCHAR(64) DEFAULT NULL COMMENT '展示昵称',
  `phone` VARCHAR(32) DEFAULT NULL COMMENT '手机号码（接口展示保留前3后4，如 138****8001）',
  `email` VARCHAR(128) DEFAULT NULL COMMENT '电子邮箱（可选）',
  `gender` TINYINT NOT NULL DEFAULT 0 COMMENT '性别：0-保密，1-男，2-女',
  `role_code` VARCHAR(32) NOT NULL DEFAULT 'student' COMMENT '主角色编码：student-考生，counselor-心理咨询师，admin-系统管理员',
  `exam_type` VARCHAR(32) DEFAULT NULL COMMENT '考试类型（仅考生）：civil_service-考公，postgraduate-考研',
  `prep_stage` VARCHAR(32) DEFAULT NULL COMMENT '备考阶段（仅考生）：early-早期准备，mid-中期复习，sprint-考前冲刺',
  `target_exam_date` DATE DEFAULT NULL COMMENT '目标考试日期（如国考/考研初试日期）',
  `privacy_level` TINYINT NOT NULL DEFAULT 1 COMMENT '隐私授权等级：0-私密（仅统计脱敏特征），1-预警触发可见（橙/红预警时向责任咨询师开放），2-完全授权（咨询师可查阅明细）',
  `emergency_contact_name` VARCHAR(64) DEFAULT NULL COMMENT '紧急联系人姓名（高危危机上报时使用，展示需脱敏）',
  `emergency_contact_phone` VARCHAR(32) DEFAULT NULL COMMENT '紧急联系人手机号（高危危机上报时使用，展示需脱敏）',
  `title_specialty` VARCHAR(128) DEFAULT NULL COMMENT '咨询师职称或擅长方向（仅咨询师）',
  `status` TINYINT NOT NULL DEFAULT 1 COMMENT '账号状态：0-禁用，1-正常',
  `last_login_at` DATETIME DEFAULT NULL COMMENT '最近登录时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sys_user_username` (`username`),
  KEY `idx_sys_user_role_exam` (`role_code`, `exam_type`, `prep_stage`),
  KEY `idx_sys_user_phone` (`phone`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统用户基础信息表（考生、心理咨询师、系统管理员）';

CREATE TABLE `sys_role` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `role_code` VARCHAR(32) NOT NULL COMMENT '角色编码：student / counselor / admin',
  `role_name` VARCHAR(64) NOT NULL COMMENT '角色中文名称',
  `description` VARCHAR(255) DEFAULT NULL COMMENT '角色职责描述',
  `status` TINYINT NOT NULL DEFAULT 1 COMMENT '状态：0-停用，1-启用',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sys_role_code` (`role_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统角色定义表';

CREATE TABLE `sys_permission` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `perm_code` VARCHAR(100) NOT NULL COMMENT '权限编码（如 warning:ticket:view）',
  `perm_name` VARCHAR(100) NOT NULL COMMENT '权限中文名称',
  `module_name` VARCHAR(64) NOT NULL COMMENT '所属功能模块名称',
  `perm_type` VARCHAR(20) NOT NULL DEFAULT 'api' COMMENT '权限类型：menu-菜单，button-按钮，api-接口',
  `route_path` VARCHAR(255) DEFAULT NULL COMMENT '前端路由或后端接口路径',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sys_permission_code` (`perm_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统权限点表（支持菜单与接口级 RBAC 管控）';

CREATE TABLE `sys_user_role` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
  `role_id` BIGINT UNSIGNED NOT NULL COMMENT '角色ID',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_role` (`user_id`, `role_id`),
  KEY `idx_user_role_role_id` (`role_id`),
  CONSTRAINT `fk_user_role_user` FOREIGN KEY (`user_id`) REFERENCES `sys_user` (`id`),
  CONSTRAINT `fk_user_role_role` FOREIGN KEY (`role_id`) REFERENCES `sys_role` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户与角色关联表';

CREATE TABLE `sys_role_permission` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `role_id` BIGINT UNSIGNED NOT NULL COMMENT '角色ID',
  `permission_id` BIGINT UNSIGNED NOT NULL COMMENT '权限ID',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_role_perm` (`role_id`, `permission_id`),
  KEY `idx_role_perm_pid` (`permission_id`),
  CONSTRAINT `fk_role_perm_role` FOREIGN KEY (`role_id`) REFERENCES `sys_role` (`id`),
  CONSTRAINT `fk_role_perm_perm` FOREIGN KEY (`permission_id`) REFERENCES `sys_permission` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='角色与权限关联表';

-- =====================================================================
-- 三、心理量表与测评记录域（PSS-10 / GAD-7 / PHQ-9）
-- =====================================================================

CREATE TABLE `scale_info` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `scale_code` VARCHAR(32) NOT NULL COMMENT '量表编码（如 PSS-10、GAD-7、PHQ-9）',
  `scale_name` VARCHAR(100) NOT NULL COMMENT '量表中文名称',
  `version` VARCHAR(20) NOT NULL DEFAULT '1.0' COMMENT '量表版本号',
  `category` VARCHAR(32) NOT NULL COMMENT '量表分类：stress-感知压力，anxiety-焦虑筛查，depression-抑郁筛查',
  `description` VARCHAR(500) DEFAULT NULL COMMENT '量表简介与指导语',
  `question_count` INT NOT NULL DEFAULT 0 COMMENT '题目总数',
  `min_score` INT NOT NULL DEFAULT 0 COMMENT '量表理论最低总分',
  `max_score` INT NOT NULL DEFAULT 0 COMMENT '量表理论最高总分',
  `estimate_minutes` INT NOT NULL DEFAULT 3 COMMENT '预计完成耗时（分钟）',
  `is_enabled` TINYINT NOT NULL DEFAULT 1 COMMENT '启用状态：0-停用，1-启用',
  `sort_order` INT NOT NULL DEFAULT 0 COMMENT '展示排序值（越小越靠前）',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_scale_info_code_ver` (`scale_code`, `version`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='心理测评量表主表';

CREATE TABLE `scale_question` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `scale_id` BIGINT UNSIGNED NOT NULL COMMENT '所属量表ID',
  `question_no` INT NOT NULL COMMENT '题号（从1开始）',
  `content` VARCHAR(500) NOT NULL COMMENT '题目中文题干',
  `dimension` VARCHAR(64) DEFAULT NULL COMMENT '映射的压力画像维度编码：load-学业负荷，time-时间焦虑，efficacy-自我效能，soma-躯体症状，support-社会支持',
  `options_json` JSON NOT NULL COMMENT '选项与分值配置 JSON（数组：[{"label":"从不","score":0},...]）',
  `is_reverse` TINYINT NOT NULL DEFAULT 0 COMMENT '是否反向计分：0-正向计分，1-反向计分',
  `is_crisis_item` TINYINT NOT NULL DEFAULT 0 COMMENT '是否危机自伤筛查项（触发一票否决高危预警）：0-否，1-是',
  `crisis_threshold` INT DEFAULT NULL COMMENT '危机筛查项触发分值阈值（得分>=该值立即触发红色预警）',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_scale_question_no` (`scale_id`, `question_no`),
  CONSTRAINT `fk_scale_question_scale` FOREIGN KEY (`scale_id`) REFERENCES `scale_info` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='心理量表题目与选项计分配置表';

CREATE TABLE `scale_norm_rule` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `scale_id` BIGINT UNSIGNED NOT NULL COMMENT '所属量表ID',
  `level_name` VARCHAR(64) NOT NULL COMMENT '评分区间名称（如 轻度感知压力）',
  `min_score` INT NOT NULL COMMENT '区间下限分值（含）',
  `max_score` INT NOT NULL COMMENT '区间上限分值（含）',
  `warning_level` TINYINT NOT NULL DEFAULT 0 COMMENT '映射预警等级：0-正常（绿），1-轻度关注（黄），2-中度预警（橙），3-高危危机（红）',
  `interpretation` VARCHAR(500) NOT NULL COMMENT '温和客观的常模结果解读文案',
  `suggestion` VARCHAR(500) NOT NULL COMMENT '个性化调适建议模板',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  KEY `idx_scale_norm_scale` (`scale_id`, `min_score`, `max_score`),
  CONSTRAINT `fk_scale_norm_scale` FOREIGN KEY (`scale_id`) REFERENCES `scale_info` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='心理量表评分常模区间与解读模板表';

CREATE TABLE `assessment_record` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '考生用户ID',
  `scale_id` BIGINT UNSIGNED NOT NULL COMMENT '测评量表ID',
  `scale_code` VARCHAR(32) NOT NULL COMMENT '量表编码快照',
  `answers_json` JSON NOT NULL COMMENT '考生作答明细 JSON（需按隐私授权动态脱敏）',
  `total_score` INT NOT NULL DEFAULT 0 COMMENT '量表计算总分',
  `dimension_scores_json` JSON DEFAULT NULL COMMENT '各维度折算得分 JSON（百分制）',
  `level_name` VARCHAR(64) DEFAULT NULL COMMENT '常模评分区间名称',
  `warning_level` TINYINT NOT NULL DEFAULT 0 COMMENT '本次测评预警等级：0-正常（绿），1-轻度关注（黄），2-中度预警（橙），3-高危危机（红）',
  `crisis_triggered` TINYINT NOT NULL DEFAULT 0 COMMENT '是否命中危机自伤筛查项：0-否，1-是',
  `report_summary` VARCHAR(500) DEFAULT NULL COMMENT '测评解读报告摘要',
  `advice_text` VARCHAR(500) DEFAULT NULL COMMENT '支持性调适建议',
  `duration_seconds` INT DEFAULT 0 COMMENT '测评作答耗时（秒）',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '提交测评时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  KEY `idx_assessment_user_time` (`user_id`, `created_at`),
  KEY `idx_assessment_warning` (`warning_level`, `crisis_triggered`),
  CONSTRAINT `fk_assessment_user` FOREIGN KEY (`user_id`) REFERENCES `sys_user` (`id`),
  CONSTRAINT `fk_assessment_scale` FOREIGN KEY (`scale_id`) REFERENCES `scale_info` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='考生心理量表测评记录表';

-- =====================================================================
-- 四、日常自评打卡与备考作息数据域
-- =====================================================================

CREATE TABLE `daily_checkin` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '考生用户ID',
  `checkin_date` DATE NOT NULL COMMENT '打卡日期',
  `stress_score` TINYINT NOT NULL COMMENT '主观压力评分（1-10分，10分为极度高压）',
  `mood_tag` VARCHAR(32) NOT NULL COMMENT '当日主要情绪标签（如 平静、焦虑、烦躁、低落、充实）',
  `energy_score` TINYINT NOT NULL DEFAULT 5 COMMENT '学习动力/精力指数（1-10分）',
  `somatic_symptoms_json` JSON DEFAULT NULL COMMENT '躯体化反应列表 JSON（如 ["失眠","心悸","头晕","疲惫"]）',
  `trigger_event` VARCHAR(200) DEFAULT NULL COMMENT '主要压力触发事件简述（如 模考滑坡、二战焦虑）',
  `mood_diary` TEXT DEFAULT NULL COMMENT '文字心情日记正文（敏感字段，按隐私授权动态脱敏）',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_daily_checkin_user_date` (`user_id`, `checkin_date`),
  KEY `idx_daily_checkin_date_score` (`checkin_date`, `stress_score`),
  CONSTRAINT `fk_daily_checkin_user` FOREIGN KEY (`user_id`) REFERENCES `sys_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='考生每日情绪与压力自评打卡表';

CREATE TABLE `study_sleep_log` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '考生用户ID',
  `log_date` DATE NOT NULL COMMENT '记录日期',
  `study_hours` DECIMAL(4,1) NOT NULL DEFAULT 0.0 COMMENT '当日有效专注学习时长（小时）',
  `sleep_hours` DECIMAL(4,1) NOT NULL DEFAULT 0.0 COMMENT '当日睡眠时长（小时）',
  `bed_time` VARCHAR(10) DEFAULT NULL COMMENT '就寝时间（HH:mm）',
  `wake_time` VARCHAR(10) DEFAULT NULL COMMENT '起床时间（HH:mm）',
  `regularity_score` TINYINT NOT NULL DEFAULT 60 COMMENT '作息规律度评分（0-100分）',
  `mock_subject` VARCHAR(64) DEFAULT NULL COMMENT '当日模考科目（可选，如 行测、申论、数学二）',
  `mock_score` DECIMAL(5,1) DEFAULT NULL COMMENT '模考得分（可选）',
  `mock_delta` DECIMAL(5,1) DEFAULT NULL COMMENT '较上次模考分数波动值（正升负降）',
  `data_source` VARCHAR(20) NOT NULL DEFAULT 'manual' COMMENT '数据来源：manual-手动录入，import-批量导入',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_study_sleep_user_date` (`user_id`, `log_date`),
  CONSTRAINT `fk_study_sleep_user` FOREIGN KEY (`user_id`) REFERENCES `sys_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='考生备考作息、学习时长与模考成绩数据表';

-- =====================================================================
-- 五、压力画像标签、快照与动态预警规则域
-- =====================================================================

CREATE TABLE `stress_tag` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `tag_code` VARCHAR(64) NOT NULL COMMENT '标签英文编码',
  `tag_name` VARCHAR(64) NOT NULL COMMENT '标签中文名称',
  `category` VARCHAR(32) NOT NULL COMMENT '标签分类：emotion-情绪体验，sleep-生理作息，cognition-认知归因，stage-考期特征',
  `description` VARCHAR(255) DEFAULT NULL COMMENT '标签含义说明',
  `rule_json` JSON DEFAULT NULL COMMENT '标签自动触发条件规则 JSON',
  `weight` DECIMAL(4,2) NOT NULL DEFAULT 1.00 COMMENT '在预警模型中的权重系数',
  `risk_hint_level` TINYINT NOT NULL DEFAULT 1 COMMENT '关联风险提示等级：0-正常，1-轻度关注，2-中度预警，3-高危危机',
  `is_enabled` TINYINT NOT NULL DEFAULT 1 COMMENT '启用状态：0-停用，1-启用',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_stress_tag_code` (`tag_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='压力画像标签体系字典表';

CREATE TABLE `user_stress_profile` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '考生用户ID',
  `snapshot_date` DATE NOT NULL COMMENT '画像快照日期',
  `dim_academic_load` DECIMAL(5,2) NOT NULL DEFAULT 0.00 COMMENT '学业负荷维度得分（0-100，越高压力越大）',
  `dim_time_anxiety` DECIMAL(5,2) NOT NULL DEFAULT 0.00 COMMENT '时间焦虑维度得分（0-100，越高压力越大）',
  `dim_self_efficacy` DECIMAL(5,2) NOT NULL DEFAULT 0.00 COMMENT '自我效能维度得分（0-100，越高状态越稳健）',
  `dim_somatic_symptom` DECIMAL(5,2) NOT NULL DEFAULT 0.00 COMMENT '躯体症状维度得分（0-100，越高症状越明显）',
  `dim_social_support` DECIMAL(5,2) NOT NULL DEFAULT 0.00 COMMENT '社会支持维度得分（0-100，越高支持越充足）',
  `overall_score` DECIMAL(5,2) NOT NULL DEFAULT 0.00 COMMENT '综合压力指数（0-100，逆向维度已转换）',
  `warning_level` TINYINT NOT NULL DEFAULT 0 COMMENT '判定预警等级：0-正常（绿），1-轻度关注（黄），2-中度预警（橙），3-高危危机（红）',
  `matched_tags_json` JSON DEFAULT NULL COMMENT '命中动态画像标签列表 JSON',
  `summary_note` VARCHAR(500) DEFAULT NULL COMMENT '温和客观的画像综合解读建议',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_profile_user_date` (`user_id`, `snapshot_date`),
  KEY `idx_profile_warning_date` (`warning_level`, `snapshot_date`),
  CONSTRAINT `fk_profile_user` FOREIGN KEY (`user_id`) REFERENCES `sys_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='考生五维压力画像快照表（支撑雷达图与趋势分析）';

CREATE TABLE `warning_rule` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `rule_code` VARCHAR(64) NOT NULL COMMENT '规则编码',
  `rule_name` VARCHAR(100) NOT NULL COMMENT '规则中文名称',
  `warning_level` TINYINT NOT NULL COMMENT '目标预警等级：0-正常（绿），1-轻度关注（黄），2-中度预警（橙），3-高危危机（红）',
  `score_min` DECIMAL(5,2) NOT NULL DEFAULT 0.00 COMMENT '综合压力指数触发下限（含）',
  `score_max` DECIMAL(5,2) NOT NULL DEFAULT 100.00 COMMENT '综合压力指数触发上限（不含或含）',
  `window_days` INT NOT NULL DEFAULT 7 COMMENT '滑动时间窗口天数',
  `consecutive_days` INT NOT NULL DEFAULT 0 COMMENT '窗口内连续异常触发天数（0表示不限制）',
  `is_veto_rule` TINYINT NOT NULL DEFAULT 0 COMMENT '是否一票否决危机规则（如 PHQ-9 第9题命中）：0-否，1-是',
  `condition_json` JSON DEFAULT NULL COMMENT '扩展组合判定条件 JSON',
  `auto_action` VARCHAR(128) NOT NULL COMMENT '自动联动动作（如 自助调适推送 / 生成工单 / 高危上报）',
  `care_message_template` VARCHAR(500) NOT NULL COMMENT '温和关爱提醒文案模板',
  `is_enabled` TINYINT NOT NULL DEFAULT 1 COMMENT '启用状态：0-停用，1-启用',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_warning_rule_code` (`rule_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='动态分级预警阈值与策略配置表';

-- =====================================================================
-- 六、心理预警工单、排班预约与危机干预闭环域
-- =====================================================================

CREATE TABLE `warning_ticket` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `ticket_no` VARCHAR(40) NOT NULL COMMENT '预警工单唯一编号（如 WT20261224001）',
  `student_id` BIGINT UNSIGNED NOT NULL COMMENT '触发预警的考生用户ID',
  `counselor_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '责任心理咨询师ID（待派发时可为空）',
  `warning_level` TINYINT NOT NULL COMMENT '当前预警等级：0-正常（绿），1-轻度关注（黄），2-中度预警（橙），3-高危危机（红）',
  `trigger_source` VARCHAR(64) NOT NULL COMMENT '触发来源：assessment-量表测评，checkin_window-连续打卡窗口，crisis_item-危机筛查项，manual-人工创建',
  `trigger_reason` VARCHAR(500) NOT NULL COMMENT '触发原因说明（客观描述指标波动）',
  `trigger_score` DECIMAL(5,2) DEFAULT NULL COMMENT '触发时综合压力指数或量表总分',
  `status` TINYINT NOT NULL DEFAULT 0 COMMENT '工单状态机：0-待派发，1-待认领，2-干预中，3-待回访，4-已降级，5-已结案，6-已转介',
  `priority` TINYINT NOT NULL DEFAULT 2 COMMENT '处理优先级：1-普通，2-关注，3-优先，4-紧急熔断',
  `due_at` DATETIME DEFAULT NULL COMMENT '建议首次响应截止时间',
  `closed_at` DATETIME DEFAULT NULL COMMENT '结案或转介完成时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '工单创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_warning_ticket_no` (`ticket_no`),
  KEY `idx_ticket_counselor_status` (`counselor_id`, `status`, `warning_level`),
  KEY `idx_ticket_student` (`student_id`),
  CONSTRAINT `fk_ticket_student` FOREIGN KEY (`student_id`) REFERENCES `sys_user` (`id`),
  CONSTRAINT `fk_ticket_counselor` FOREIGN KEY (`counselor_id`) REFERENCES `sys_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='心理预警工单主表';

CREATE TABLE `counselor_schedule` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `counselor_id` BIGINT UNSIGNED NOT NULL COMMENT '心理咨询师ID',
  `schedule_date` DATE NOT NULL COMMENT '排班日期',
  `start_time` VARCHAR(10) NOT NULL COMMENT '时段开始时间（HH:mm）',
  `end_time` VARCHAR(10) NOT NULL COMMENT '时段结束时间（HH:mm）',
  `consult_mode` VARCHAR(20) NOT NULL DEFAULT 'online' COMMENT '咨询方式：online-线上语音/视频，offline-线下面谈',
  `location` VARCHAR(128) DEFAULT NULL COMMENT '线下面谈地点或线上会议说明',
  `max_quota` INT NOT NULL DEFAULT 1 COMMENT '可预约人数上限',
  `booked_count` INT NOT NULL DEFAULT 0 COMMENT '已预约人数',
  `status` TINYINT NOT NULL DEFAULT 1 COMMENT '排班状态：0-停用/关闭，1-开放预约，2-已约满',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  KEY `idx_schedule_counselor_date` (`counselor_id`, `schedule_date`),
  CONSTRAINT `fk_schedule_counselor` FOREIGN KEY (`counselor_id`) REFERENCES `sys_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='心理咨询师排班可预约时段表';

CREATE TABLE `appointment_record` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `student_id` BIGINT UNSIGNED NOT NULL COMMENT '考生用户ID',
  `counselor_id` BIGINT UNSIGNED NOT NULL COMMENT '心理咨询师ID',
  `schedule_id` BIGINT UNSIGNED NOT NULL COMMENT '关联排班时段ID',
  `ticket_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '关联预警工单ID（自助预约可为空）',
  `status` TINYINT NOT NULL DEFAULT 0 COMMENT '预约状态：0-待确认，1-已确认，2-已完成，3-已改期，4-已取消',
  `student_note` VARCHAR(500) DEFAULT NULL COMMENT '考生预约简述（按隐私授权展示）',
  `cancel_reason` VARCHAR(255) DEFAULT NULL COMMENT '取消或改期说明',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  KEY `idx_appointment_student` (`student_id`, `status`),
  KEY `idx_appointment_counselor` (`counselor_id`, `status`),
  CONSTRAINT `fk_appt_student` FOREIGN KEY (`student_id`) REFERENCES `sys_user` (`id`),
  CONSTRAINT `fk_appt_counselor` FOREIGN KEY (`counselor_id`) REFERENCES `sys_user` (`id`),
  CONSTRAINT `fk_appt_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `counselor_schedule` (`id`),
  CONSTRAINT `fk_appt_ticket` FOREIGN KEY (`ticket_id`) REFERENCES `warning_ticket` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='心理咨询预约调度记录表';

CREATE TABLE `intervention_record` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `ticket_id` BIGINT UNSIGNED NOT NULL COMMENT '关联预警工单ID',
  `counselor_id` BIGINT UNSIGNED NOT NULL COMMENT '执行干预的心理咨询师ID',
  `intervention_mode` VARCHAR(32) NOT NULL COMMENT '干预方式：phone-电话关爱，online-线上咨询，offline-线下面谈，followup-书面回访',
  `summary` VARCHAR(1000) NOT NULL COMMENT '结构化干预过程摘要',
  `reassess_level` TINYINT NOT NULL COMMENT '干预后再评估预警等级：0-正常（绿），1-轻度关注（黄），2-中度预警（橙），3-高危危机（红）',
  `conclusion` VARCHAR(32) NOT NULL COMMENT '阶段性结论：continue-继续跟进，downgrade-评估降级，close-建议结案，refer-转介上报',
  `next_followup_at` DATETIME DEFAULT NULL COMMENT '下次回访计划时间',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '记录时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  KEY `idx_intervention_ticket` (`ticket_id`, `created_at`),
  CONSTRAINT `fk_intervention_ticket` FOREIGN KEY (`ticket_id`) REFERENCES `warning_ticket` (`id`),
  CONSTRAINT `fk_intervention_counselor` FOREIGN KEY (`counselor_id`) REFERENCES `sys_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='干预过程记录与闭环跟踪表';

CREATE TABLE `crisis_referral` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `ticket_id` BIGINT UNSIGNED NOT NULL COMMENT '关联高危预警工单ID',
  `reporter_id` BIGINT UNSIGNED NOT NULL COMMENT '上报咨询师ID',
  `crisis_level` TINYINT NOT NULL DEFAULT 3 COMMENT '危机等级：2-中高度升级，3-高危紧急',
  `reason_detail` VARCHAR(1000) NOT NULL COMMENT '危机上报原因与风险研判说明',
  `emergency_contact_notified` TINYINT NOT NULL DEFAULT 0 COMMENT '是否已通知紧急联系人：0-未通知，1-已通知',
  `referral_target` VARCHAR(200) DEFAULT NULL COMMENT '转介目标单位/机构（如 校医院/精神卫生专科中心）',
  `referral_status` TINYINT NOT NULL DEFAULT 0 COMMENT '转介处置状态：0-待上级审核，1-协同处置中，2-已完成转介，3-已解除危机',
  `coordination_note` VARCHAR(1000) DEFAULT NULL COMMENT '多方协同处置跟踪记录',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '上报时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  KEY `idx_crisis_ticket_status` (`ticket_id`, `referral_status`),
  CONSTRAINT `fk_crisis_ticket` FOREIGN KEY (`ticket_id`) REFERENCES `warning_ticket` (`id`),
  CONSTRAINT `fk_crisis_reporter` FOREIGN KEY (`reporter_id`) REFERENCES `sys_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='高危危机事件上报与转介联动表';

-- =====================================================================
-- 七、自助调适资源、消息触达与安全审计域
-- =====================================================================

CREATE TABLE `resource_item` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `title` VARCHAR(150) NOT NULL COMMENT '资源标题',
  `resource_type` VARCHAR(32) NOT NULL COMMENT '资源类型：audio-放松音频，article-疏导文章，exercise-交互练习，hotline-心理援助热线',
  `category` VARCHAR(64) NOT NULL COMMENT '分类名称（如 正念呼吸、考前脱敏、认知重构、援助热线）',
  `summary` VARCHAR(500) DEFAULT NULL COMMENT '内容简介或热线说明',
  `content` TEXT DEFAULT NULL COMMENT '图文正文或练习步骤指导',
  `media_url` VARCHAR(255) DEFAULT NULL COMMENT '音频或外部安全链接地址',
  `duration_minutes` INT DEFAULT 0 COMMENT '建议练习时长（分钟，热线类为0）',
  `bind_tags_json` JSON DEFAULT NULL COMMENT '绑定的画像标签编码列表 JSON（用于精准推送）',
  `is_published` TINYINT NOT NULL DEFAULT 1 COMMENT '上下架状态：0-下架，1-上架',
  `view_count` INT NOT NULL DEFAULT 0 COMMENT '浏览或使用次数',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  KEY `idx_resource_type_pub` (`resource_type`, `is_published`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='干预资源、自助调适课程与援助热线库表';

CREATE TABLE `resource_practice_log` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '考生用户ID',
  `resource_id` BIGINT UNSIGNED NOT NULL COMMENT '练习资源ID',
  `completed_minutes` INT NOT NULL DEFAULT 0 COMMENT '实际完成时长（分钟）',
  `mood_after_score` TINYINT DEFAULT NULL COMMENT '练习后放松感受评分（1-10分，越高越舒缓）',
  `note` VARCHAR(255) DEFAULT NULL COMMENT '练习心得备注',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '练习打卡时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  KEY `idx_practice_user_time` (`user_id`, `created_at`),
  CONSTRAINT `fk_practice_user` FOREIGN KEY (`user_id`) REFERENCES `sys_user` (`id`),
  CONSTRAINT `fk_practice_resource` FOREIGN KEY (`resource_id`) REFERENCES `resource_item` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='考生自助放松训练打卡记录表';

CREATE TABLE `notification_message` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `user_id` BIGINT UNSIGNED NOT NULL COMMENT '接收用户ID',
  `msg_type` VARCHAR(32) NOT NULL COMMENT '消息类型：assessment_remind-测评提醒，appointment-预约通知，warning_care-预警关爱，push_article-疏导推送，ticket_task-工单派发',
  `title` VARCHAR(120) NOT NULL COMMENT '消息标题',
  `content` VARCHAR(500) NOT NULL COMMENT '温和客观的消息正文',
  `is_read` TINYINT NOT NULL DEFAULT 0 COMMENT '已读状态：0-未读，1-已读',
  `related_biz_type` VARCHAR(64) DEFAULT NULL COMMENT '关联业务类型（如 warning_ticket、appointment_record）',
  `related_biz_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '关联业务记录ID',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '发送时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  KEY `idx_msg_user_read` (`user_id`, `is_read`, `created_at`),
  CONSTRAINT `fk_msg_user` FOREIGN KEY (`user_id`) REFERENCES `sys_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='站内消息提醒、预约通知与预警关爱推送表';

CREATE TABLE `audit_log` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `operator_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '操作人用户ID（匿名登录失败可为空）',
  `operator_username` VARCHAR(64) DEFAULT NULL COMMENT '操作人账号快照',
  `operator_role` VARCHAR(32) DEFAULT NULL COMMENT '操作人角色编码',
  `module_name` VARCHAR(64) NOT NULL COMMENT '所属模块（如 认证、隐私脱敏、预警工单、策略配置）',
  `action_type` VARCHAR(64) NOT NULL COMMENT '操作动作（如 login、view_sensitive、update_rule、export_report）',
  `target_table` VARCHAR(64) DEFAULT NULL COMMENT '操作目标数据表',
  `target_id` VARCHAR(64) DEFAULT NULL COMMENT '操作目标记录ID',
  `request_path` VARCHAR(255) DEFAULT NULL COMMENT '请求接口路径',
  `client_ip` VARCHAR(64) DEFAULT NULL COMMENT '客户端 IP 地址',
  `detail_json` JSON DEFAULT NULL COMMENT '脱敏后的变更摘要或查询上下文 JSON',
  `is_high_risk` TINYINT NOT NULL DEFAULT 0 COMMENT '是否高敏审计事件：0-普通，1-高敏',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '操作发生时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  KEY `idx_audit_operator_time` (`operator_id`, `created_at`),
  KEY `idx_audit_high_risk` (`is_high_risk`, `action_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统安全与高敏操作审计日志表（只追加留痕）';

CREATE TABLE `scoring_model_config` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
  `model_code` VARCHAR(64) NOT NULL COMMENT '评分模型编码（唯一）',
  `model_name` VARCHAR(100) NOT NULL COMMENT '评分模型中文名称',
  `weight_load` DECIMAL(4,2) NOT NULL DEFAULT 0.25 COMMENT '学业负荷维度权重（五维合计需为1.00）',
  `weight_time` DECIMAL(4,2) NOT NULL DEFAULT 0.25 COMMENT '时间焦虑维度权重（五维合计需为1.00）',
  `weight_efficacy` DECIMAL(4,2) NOT NULL DEFAULT 0.20 COMMENT '自我效能维度权重（逆向转换参与压力计算）',
  `weight_soma` DECIMAL(4,2) NOT NULL DEFAULT 0.15 COMMENT '躯体症状维度权重（五维合计需为1.00）',
  `weight_support` DECIMAL(4,2) NOT NULL DEFAULT 0.15 COMMENT '社会支持维度权重（逆向转换参与压力计算）',
  `scale_blend_ratio` DECIMAL(4,2) NOT NULL DEFAULT 0.55 COMMENT '主观量表指标融合占比（与行为占比合计为1.00）',
  `behavior_blend_ratio` DECIMAL(4,2) NOT NULL DEFAULT 0.45 COMMENT '客观行为与打卡指标融合占比',
  `formula_note` VARCHAR(500) DEFAULT NULL COMMENT '评分模型计算公式与设计说明',
  `is_active` TINYINT NOT NULL DEFAULT 1 COMMENT '是否当前启用模型：0-否，1-是',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `is_deleted` TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除标记：0-未删除，1-已删除',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_scoring_model_code` (`model_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='五维压力画像评分模型权重与融合参数配置表';

-- =====================================================================
-- 八、初始化基础元数据与演示模拟测试数据（INSERT）
-- =====================================================================

-- 1. 角色定义（3 类核心角色）
INSERT INTO `sys_role` (`id`, `role_code`, `role_name`, `description`) VALUES
(1, 'student', '考生用户', '考公/考研备考群体，支持自评打卡、量表测评、压力画像查看、自助调适与隐私授权设置'),
(2, 'counselor', '心理咨询师', '负责预警工单认领、排班预约调度、结构化干预记录与高危危机上报转介'),
(3, 'admin', '系统管理员', '负责量表题库、评分模型、预警规则、标签体系、态势大屏、权限脱敏与操作审计管理');

-- 2. 细粒度权限点定义
INSERT INTO `sys_permission` (`id`, `perm_code`, `perm_name`, `module_name`, `perm_type`, `route_path`) VALUES
(1, 'student:profile:view', '查看个人压力画像', '考生端', 'api', '/api/v1/demo/student/overview'),
(2, 'student:privacy:update', '修改个人隐私授权级别', '考生端', 'api', '/api/v1/auth/privacy'),
(3, 'student:assessment:submit', '提交心理量表测评', '考生端', 'api', '/api/v1/assessments'),
(4, 'student:checkin:create', '提交每日情绪压力打卡', '考生端', 'api', '/api/v1/checkins'),
(5, 'counselor:ticket:view', '查看授权范围内预警工单', '咨询师端', 'api', '/api/v1/demo/counselor/tickets'),
(6, 'counselor:intervention:write', '录入干预跟进记录', '咨询师端', 'api', '/api/v1/interventions'),
(7, 'counselor:schedule:manage', '管理排班与预约', '咨询师端', 'api', '/api/v1/schedules'),
(8, 'counselor:crisis:report', '上报高危危机并转介', '咨询师端', 'api', '/api/v1/crisis-referrals'),
(9, 'admin:dashboard:view', '查看群体心理态势聚合看板', '管理端', 'api', '/api/v1/demo/admin/overview'),
(10, 'admin:scale:manage', '管理心理量表与题库', '管理端', 'api', '/api/v1/admin/scales'),
(11, 'admin:rule:manage', '配置预警阈值与标签规则', '管理端', 'api', '/api/v1/admin/warning-rules'),
(12, 'admin:audit:view', '查阅系统操作审计日志', '管理端', 'api', '/api/v1/admin/audit-logs');

INSERT INTO `sys_role_permission` (`role_id`, `permission_id`) VALUES
(1, 1), (1, 2), (1, 3), (1, 4),
(2, 5), (2, 6), (2, 7), (2, 8),
(3, 5), (3, 9), (3, 10), (3, 11), (3, 12);

-- 3. 预置演示用户（统一明文密码：123456，每账号独立随机盐 PBKDF2-SHA256 哈希）
INSERT INTO `sys_user` (
  `id`, `username`, `password_hash`, `real_name`, `nickname`, `phone`, `email`, `gender`,
  `role_code`, `exam_type`, `prep_stage`, `target_exam_date`, `privacy_level`,
  `emergency_contact_name`, `emergency_contact_phone`, `title_specialty`, `status`, `last_login_at`
) VALUES
(1, 'admin', 'pbkdf2_sha256$100000$79c0eb80f098eaec73158bf5152aed47$a18fd6bf1f0719d7109951b091019154624ae7074ff512a299ef028ec134efdf', '王建国', '系统管理员', '13900000001', 'admin@example.edu.cn', 1, 'admin', NULL, NULL, NULL, 0, NULL, NULL, '平台治理与心理数据合规管理', 1, '2026-12-24 09:00:00'),
(2, 'counselor', 'pbkdf2_sha256$100000$2cc0efbeeb7be24001640e37a5240e34$5afd4fc1c451098579676d70fe6a44122157b7bb539d7d88185232f7ae0db11c', '林知微', '林老师', '13900000002', 'linzw@example.edu.cn', 2, 'counselor', NULL, NULL, NULL, 0, NULL, NULL, '国家二级心理咨询师｜考前焦虑与CBT干预', 1, '2026-12-24 09:30:00'),
(3, 'counselor2', 'pbkdf2_sha256$100000$406698b5c7336caf16a97e185bb6a0e8$7093a7b3139862f7452a090e60567e64315f38585db0838fd9db3f28babe4e28', '陈致远', '陈老师', '13900000003', 'chenzy@example.edu.cn', 1, 'counselor', NULL, NULL, NULL, 0, NULL, NULL, '高校心理辅导教师｜危机干预与睡眠调节', 1, '2026-12-23 18:10:00'),
(4, 'student', 'pbkdf2_sha256$100000$84274c572169daf72de779a839ccdb03$1345f2db93a519e60f27891f30f8a3ce20146fadfce9aaeae12d4fa88fb42132', '张明远', '明远同学', '13800138001', 'zmy@example.edu.cn', 1, 'student', 'postgraduate', 'sprint', '2026-12-26', 1, '张宏伟', '13700137001', NULL, 1, '2026-12-24 10:15:00'),
(5, 'stu_li', 'pbkdf2_sha256$100000$54cc440fa1812464c32d43d5c9d9ba9a$cadff016fcd417765f7c3b3f24beac8b19ff70a9d18fdab21fcd847683246316', '李思琪', '思琪备考中', '13800138002', 'lsq@example.edu.cn', 2, 'student', 'civil_service', 'mid', '2027-03-15', 2, '李国强', '13700137002', NULL, 1, '2026-12-23 21:20:00'),
(6, 'stu_wang', 'pbkdf2_sha256$100000$bc5ff4fb468e0799b91a1ad48296eab1$e4546a61c1308d6e413abd46a01d7df5dbf8c1ea9b8f80701e2c5c7558cf8991', '王浩然', '浩然加油', '13800138003', 'whr@example.edu.cn', 1, 'student', 'postgraduate', 'mid', '2027-12-20', 0, '王志刚', '13700137003', NULL, 1, '2026-12-22 22:05:00'),
(7, 'stu_zhao', 'pbkdf2_sha256$100000$ab40ea3db873c9d611b014ae30c07ec1$ae0bc2c18f2af0c26d06eb8aa9cb8838dc020aa717cb84b95b3ff7ee21133d5b', '赵雨桐', '雨桐', '13800138004', 'zyt@example.edu.cn', 2, 'student', 'civil_service', 'sprint', '2026-12-29', 1, '赵丽华', '13700137004', NULL, 1, '2026-12-24 08:40:00'),
(8, 'stu_chen', 'pbkdf2_sha256$100000$27478860e8608dac78447a66fcd4e98d$22949146d227a65504031b9da1d06980fe57f7b66e70b73fbf94cd4046f8e76a', '陈子涵', '子涵', '13800138005', 'czh@example.edu.cn', 2, 'student', 'postgraduate', 'early', '2027-12-20', 2, '陈建平', '13700137005', NULL, 1, '2026-12-21 19:00:00'),
(9, 'stu_zhou', 'pbkdf2_sha256$100000$5089c0dd071e7731eb6709c46edf642b$7d2ff01e8016bdd9dd44cecf916107ff2f5ce85c1b30a1e044fb296f13ec556e', '周宇轩', '宇轩', '13800138006', 'zyx@example.edu.cn', 1, 'student', 'civil_service', 'early', '2027-11-28', 0, '周明', '13700137006', NULL, 1, '2026-12-23 15:30:00'),
(10, 'stu_wu', 'pbkdf2_sha256$100000$6e265c35c3371780a5d84344de467d7a$5566bed3645a7c52a9552e5dae07d8ec111e950baad0191d7748a8462f5940bb', '欧阳雪', '小雪备考', '13800138007', 'oyx@example.edu.cn', 2, 'student', 'postgraduate', 'sprint', '2026-12-26', 1, '欧阳军', '13700137007', NULL, 1, '2026-12-24 07:50:00');

INSERT INTO `sys_user_role` (`user_id`, `role_id`) VALUES
(1, 3), (2, 2), (3, 2),
(4, 1), (5, 1), (6, 1), (7, 1), (8, 1), (9, 1), (10, 1);

-- 4. 心理测评量表主表（PSS-10 + GAD-7 + PHQ-9）
INSERT INTO `scale_info` (`id`, `scale_code`, `scale_name`, `version`, `category`, `description`, `question_count`, `min_score`, `max_score`, `estimate_minutes`, `is_enabled`, `sort_order`) VALUES
(1, 'PSS-10', '感知压力量表（PSS-10）', '1.0', 'stress', '请回想过去一个月里您在备考与日常生活中的感受，选择最符合实际情况的频率。本量表包含4道反向计分题（第4、5、7、8题）。测评结果仅作自我觉察参考。', 10, 0, 40, 3, 1, 1),
(2, 'GAD-7', '广泛性焦虑自评量表（GAD-7）', '1.0', 'anxiety', '请回想过去两周内，您被下列焦虑相关问题困扰的频率。请根据第一直觉客观作答，无对错之分。', 7, 0, 21, 2, 1, 2),
(3, 'PHQ-9', '健康问卷抑郁筛查量表（PHQ-9）', '1.0', 'depression', '请回想过去两周内，您被下列情绪与身体低落问题困扰的频率。第9题用于安全关爱筛查，如出现相关困扰，请随时联系咨询师或拨打心理援助热线。', 9, 0, 27, 3, 1, 3);

-- 5. 量表题目（共 26 道标准中文题干与 JSON 选项配置）
-- 5.1 PSS-10（10题，第4、5、7、8题为反向计分）
INSERT INTO `scale_question` (`scale_id`, `question_no`, `content`, `dimension`, `options_json`, `is_reverse`, `is_crisis_item`, `crisis_threshold`) VALUES
(1, 1, '在过去的一个月里，有多少次因为发生意外的事情而感到心烦意乱？', 'time', '[{"label":"从不","score":0},{"label":"几乎不","score":1},{"label":"有时","score":2},{"label":"经常","score":3},{"label":"总是","score":4}]', 0, 0, NULL),
(1, 2, '在过去的一个月里，有多少次感到无法控制生活中重要的事情（如复习进度或成绩起伏）？', 'time', '[{"label":"从不","score":0},{"label":"几乎不","score":1},{"label":"有时","score":2},{"label":"经常","score":3},{"label":"总是","score":4}]', 0, 0, NULL),
(1, 3, '在过去的一个月里，有多少次感到紧张和压力很大？', 'load', '[{"label":"从不","score":0},{"label":"几乎不","score":1},{"label":"有时","score":2},{"label":"经常","score":3},{"label":"总是","score":4}]', 0, 0, NULL),
(1, 4, '在过去的一个月里，有多少次觉得自己能成功应对备考中出现的烦扰问题？', 'efficacy', '[{"label":"从不","score":0},{"label":"几乎不","score":1},{"label":"有时","score":2},{"label":"经常","score":3},{"label":"总是","score":4}]', 1, 0, NULL),
(1, 5, '在过去的一个月里，有多少次觉得备考生活正按照您的计划顺利发展？', 'efficacy', '[{"label":"从不","score":0},{"label":"几乎不","score":1},{"label":"有时","score":2},{"label":"经常","score":3},{"label":"总是","score":4}]', 1, 0, NULL),
(1, 6, '在过去的一个月里，有多少次觉得自己无法完成所有必须完成的复习任务？', 'load', '[{"label":"从不","score":0},{"label":"几乎不","score":1},{"label":"有时","score":2},{"label":"经常","score":3},{"label":"总是","score":4}]', 0, 0, NULL),
(1, 7, '在过去的一个月里，有多少次能够较好地控制自己的烦躁情绪？', 'efficacy', '[{"label":"从不","score":0},{"label":"几乎不","score":1},{"label":"有时","score":2},{"label":"经常","score":3},{"label":"总是","score":4}]', 1, 0, NULL),
(1, 8, '在过去的一个月里，有多少次觉得自己能够掌控目前的复习节奏与全局？', 'efficacy', '[{"label":"从不","score":0},{"label":"几乎不","score":1},{"label":"有时","score":2},{"label":"经常","score":3},{"label":"总是","score":4}]', 1, 0, NULL),
(1, 9, '在过去的一个月里，有多少次因为遇到超出自己控制的事情而感到生气或挫败？', 'support', '[{"label":"从不","score":0},{"label":"几乎不","score":1},{"label":"有时","score":2},{"label":"经常","score":3},{"label":"总是","score":4}]', 0, 0, NULL),
(1, 10, '在过去的一个月里，有多少次感到困难越积越多，以至于自己难以克服？', 'load', '[{"label":"从不","score":0},{"label":"几乎不","score":1},{"label":"有时","score":2},{"label":"经常","score":3},{"label":"总是","score":4}]', 0, 0, NULL);

-- 5.2 GAD-7（7题）
INSERT INTO `scale_question` (`scale_id`, `question_no`, `content`, `dimension`, `options_json`, `is_reverse`, `is_crisis_item`, `crisis_threshold`) VALUES
(2, 1, '过去两周内，感到紧张、焦虑或急切', 'time', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL),
(2, 2, '过去两周内，不能够停止或控制担忧', 'time', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL),
(2, 3, '过去两周内，对各种各样的事情担忧过多', 'time', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL),
(2, 4, '过去两周内，很难放松下来', 'soma', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL),
(2, 5, '过去两周内，由于不安而无法静坐专注学习', 'load', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL),
(2, 6, '过去两周内，变得容易烦恼或急躁', 'support', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL),
(2, 7, '过去两周内，感到似乎将有不好的事情发生而害怕', 'time', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL);

-- 5.3 PHQ-9（9题，第9题为危机筛查项）
INSERT INTO `scale_question` (`scale_id`, `question_no`, `content`, `dimension`, `options_json`, `is_reverse`, `is_crisis_item`, `crisis_threshold`) VALUES
(3, 1, '过去两周内，做事时提不起劲或没有兴趣', 'efficacy', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL),
(3, 2, '过去两周内，感到心情低落、沮丧或绝望', 'efficacy', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL),
(3, 3, '过去两周内，入睡困难、睡不安稳或睡眠过多', 'soma', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL),
(3, 4, '过去两周内，感觉疲倦或没有活力', 'soma', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL),
(3, 5, '过去两周内，食欲不振或吃得太多', 'soma', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL),
(3, 6, '过去两周内，觉得自己很糟，或觉得自己很失败、让家人失望', 'efficacy', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL),
(3, 7, '过去两周内，对复习、阅读或看课程视频等事情难以集中注意力', 'load', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL),
(3, 8, '过去两周内，动作或说话速度慢到别人已察觉，或相反地烦躁坐立不安', 'soma', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 0, NULL),
(3, 9, '过去两周内，有不如死掉或用某种方式伤害自己的念头', 'support', '[{"label":"完全不会","score":0},{"label":"好几天","score":1},{"label":"超过一半的天数","score":2},{"label":"几乎每天","score":3}]', 0, 1, 1);

-- 6. 量表常模评分区间与温和解读模板
INSERT INTO `scale_norm_rule` (`scale_id`, `level_name`, `min_score`, `max_score`, `warning_level`, `interpretation`, `suggestion`) VALUES
(1, '压力状态平稳', 0, 13, 0, '近期感知压力处于较低水平，整体节奏把握较为稳健。', '请继续保持规律作息与适度休息，每周留出固定放松时段。'),
(1, '轻度感知压力', 14, 21, 1, '近期感受到一定的备考负荷，这在冲刺或阶段切换期十分常见。', '建议拆分每日任务清单，尝试每天 10 分钟正念呼吸练习并保证 7 小时睡眠。'),
(1, '中度感知压力', 22, 26, 2, '近期压力累积较明显，可能已开始影响专注效率与情绪恢复。', '建议适当下调近期完美主义预期，可预约学校心理咨询师聊聊当前备考节奏。'),
(1, '高度感知压力', 27, 40, 3, '近期处于高负荷紧绷状态，身心都在向您发出需要休整与支持的信号。', '请先暂停高强度刷题，及时联系心理咨询师获得一对一支持，必要时寻求家人陪伴。'),
(2, '焦虑处于正常范围', 0, 4, 0, '近期几乎未被明显焦虑情绪困扰，心态较为平和。', '保持当前复习节律，遇到波动时可用深呼吸快速安抚。'),
(2, '轻度焦虑关注', 5, 9, 1, '近期偶有紧张担忧，属于面对重要考试时的正常心理提醒。', '可使用“担忧记录纸”写下可控与不可控事项，并配合渐进式肌肉放松。'),
(2, '中度焦虑预警', 10, 14, 2, '近期焦虑持续时间较长，可能伴随难以静心或入睡变慢。', '建议减少无效熬夜与横向攀比，主动预约心理咨询师开展认知调适。'),
(2, '重度焦虑高危', 15, 21, 3, '近期焦虑程度较重，已明显影响正常备考与生活体验。', '请优先照顾身心健康，尽快联系专业心理咨询师或拨打 24 小时心理援助热线寻求支持。'),
(3, '情绪状态良好', 0, 4, 0, '近期情绪能量较为稳定，对备考日常保持着基本的兴趣与节奏。', '继续维持良好睡眠、户外散步与社会联结。'),
(3, '轻度情绪低落', 5, 9, 1, '近期可能感到些许疲惫或动力波动，建议给自己一点缓冲空间。', '尝试每天记录一件微小成就，并与信任的朋友或研友适度倾诉。'),
(3, '中度抑郁倾向预警', 10, 14, 2, '近期低落与倦怠感持续偏高，专注与自我评价可能受到影响。', '建议尽快预约心理咨询师进行支持性会谈，切勿独自硬扛。'),
(3, '中重度/重度抑郁高危', 15, 27, 3, '近期情绪能量明显耗竭，您现在不需要一个人面对这一切。', '请立即联系专业心理咨询师、身边信任的亲友或前往正规医疗机构心理科获取专业评估与陪伴。');

-- 7. 压力画像标签体系（10 条四分类标签）
INSERT INTO `stress_tag` (`tag_code`, `tag_name`, `category`, `description`, `rule_json`, `weight`, `risk_hint_level`, `is_enabled`) VALUES
('tag_study_overload', '重度学业超负荷', 'cognition', '日均有效学习时长过高且主观负荷得分高', '{"dim_academic_load_gte":80,"study_hours_gte":11.5}', 1.30, 2, 1),
('tag_sprint_time_anxiety', '冲刺期时间焦虑', 'stage', '距考期不足30天且时间焦虑维度偏高', '{"prep_stage":"sprint","dim_time_anxiety_gte":75}', 1.25, 2, 1),
('tag_sleep_disruption', '躯体化失眠高发', 'sleep', '近期多次记录入睡困难/早醒且睡眠不足', '{"sleep_hours_lte":5.5,"somatic":"失眠"}', 1.35, 2, 1),
('tag_low_efficacy', '自我效能感滑坡', 'cognition', '模考波动后自我怀疑加重，复习信心偏低', '{"dim_self_efficacy_lte":40}', 1.20, 1, 1),
('tag_social_isolation', '备考社交孤立', 'emotion', '长期独自闭关复习，社会支持评分偏低', '{"dim_social_support_lte":40}', 1.15, 1, 1),
('tag_mock_fluctuation', '模考成绩震荡敏感', 'stage', '最近模考成绩下滑超过10分引发情绪波动', '{"mock_delta_lte":-10}', 1.10, 1, 1),
('tag_mood_climbing', '连续压力爬坡', 'emotion', '7天滑动窗口内主观压力分连续上升', '{"window_days":7,"consecutive_rise_days":3}', 1.30, 1, 1),
('tag_crisis_alert', '危机筛查重点关爱', 'emotion', '量表命中安全筛查项，需立即人工关怀介入', '{"crisis_item_triggered":true}', 2.00, 3, 1),
('tag_stable_rhythm', '作息稳健型', 'sleep', '睡眠与学习规律度均保持在较高水平', '{"regularity_score_gte":80}', 0.80, 0, 1),
('tag_resilient_prep', '积极调适型', 'cognition', '压力可控且能主动使用放松训练课程', '{"overall_score_lt":55}', 0.70, 0, 1);

-- 8. 四级动态预警规则配置
INSERT INTO `warning_rule` (`rule_code`, `rule_name`, `warning_level`, `score_min`, `score_max`, `window_days`, `consecutive_days`, `is_veto_rule`, `condition_json`, `auto_action`, `care_message_template`, `is_enabled`) VALUES
('RULE_GREEN_NORMAL', '绿色正常常态守护', 0, 0.00, 60.00, 7, 0, 0, '{"note":"综合压力指数低于60且无异常波动"}', '常态化鼓励与方法推荐', '你最近的备考状态整体稳健，记得保持喝水、规律睡眠与适当拉伸哦。', 1),
('RULE_YELLOW_MILD', '黄色轻度关注预警', 1, 60.00, 75.00, 7, 3, 0, '{"rise_days_gte":3}', '站内关怀提醒并推送正念减压课程', '最近几天你的压力好像有一点点往上走，这很正常。不妨试试 5 分钟呼吸放松练习，给自己充充电。', 1),
('RULE_ORANGE_MODERATE', '橙色中度干预预警', 2, 75.00, 85.00, 7, 5, 0, '{"sleep_abnormal_days_gte":4}', '自动生成预警工单并引导预约咨询师', '系统觉察到你近期承受了较大负荷。你不需要一个人扛下所有，随时可以在“咨询预约”中找老师聊聊。', 1),
('RULE_RED_CRISIS', '红色高危危机熔断', 3, 85.00, 100.00, 7, 0, 1, '{"crisis_item_override":true}', '一票否决置顶派单、展示援助热线并启动转介评估', '我们非常关心你此刻的感受。如果你正感到非常难熬，请立刻联系身边的老师或拨打 24 小时心理援助热线 400-161-9995 / 12356，我们始终在这里陪伴你。', 1);

-- 9. 量表测评记录（10 条演示数据，覆盖绿/黄/橙/红四级预警与隐私级别）
INSERT INTO `assessment_record` (`id`, `user_id`, `scale_id`, `scale_code`, `answers_json`, `total_score`, `dimension_scores_json`, `level_name`, `warning_level`, `crisis_triggered`, `report_summary`, `advice_text`, `duration_seconds`, `created_at`) VALUES
(1, 4, 1, 'PSS-10', '{"1":3,"2":3,"3":4,"4":1,"5":1,"6":3,"7":2,"8":1,"9":3,"10":3}', 26, '{"academic_load":83,"time_anxiety":75,"self_efficacy":31,"somatic_symptom":70,"social_support":50}', '中度感知压力', 2, 0, '考研冲刺阶段感知压力偏高，任务紧迫感与时间失控感较为突出。', '建议拆分剩余天数任务清单，并优先预约心理咨询师进行一次考前减压梳理。', 195, '2026-12-23 20:10:00'),
(2, 4, 2, 'GAD-7', '{"1":2,"2":2,"3":2,"4":2,"5":1,"6":2,"7":1}', 12, '{"academic_load":55,"time_anxiety":78,"self_efficacy":45,"somatic_symptom":67,"social_support":48}', '中度焦虑预警', 2, 0, '考前两周焦虑水平持续在中等区间，伴随放松困难与易烦躁。', '睡前减少看群内焦虑信息，使用 4-7-8 呼吸练习帮助神经系统降温。', 112, '2026-12-24 09:50:00'),
(3, 5, 1, 'PSS-10', '{"1":2,"2":2,"3":2,"4":2,"5":2,"6":2,"7":3,"8":2,"9":1,"10":2}', 18, '{"academic_load":58,"time_anxiety":52,"self_efficacy":56,"somatic_symptom":48,"social_support":68}', '轻度感知压力', 1, 0, '考公中期复习阶段压力轻度上扬，整体自我控制感仍较稳定。', '保持每周半天户外放松时间，避免因单次模考题难而自我否定。', 168, '2026-12-22 19:30:00'),
(4, 6, 1, 'PSS-10', '{"1":1,"2":1,"3":2,"4":3,"5":3,"6":1,"7":3,"8":3,"9":1,"10":1}', 11, '{"academic_load":38,"time_anxiety":32,"self_efficacy":75,"somatic_symptom":28,"social_support":76}', '压力状态平稳', 0, 0, '备考压力控制良好，自我效能感与时间掌控感较强。', '继续维持健康复习节奏，做好阶段复盘。', 150, '2026-12-20 14:20:00'),
(5, 7, 2, 'GAD-7', '{"1":3,"2":2,"3":3,"4":2,"5":2,"6":2,"7":2}', 16, '{"academic_load":76,"time_anxiety":89,"self_efficacy":36,"somatic_symptom":78,"social_support":42}', '重度焦虑高危', 3, 0, '省考/国考临近，多项焦虑症状几乎每天出现，身心负荷已达高位。', '请立即联系咨询师开展干预支持，必要时暂缓高强度刷题并寻求亲友陪伴。', 124, '2026-12-24 08:15:00'),
(6, 7, 3, 'PHQ-9', '{"1":2,"2":2,"3":3,"4":3,"5":2,"6":2,"7":2,"8":1,"9":0}', 17, '{"academic_load":74,"time_anxiety":82,"self_efficacy":34,"somatic_symptom":86,"social_support":45}', '中重度/重度抑郁高危', 3, 0, '近期低落疲惫与睡眠困扰明显叠加，虽未触发自伤筛查项，但需高度关爱。', '已自动升级为高危预警工单，请尽快与值班心理咨询师面对面沟通。', 180, '2026-12-24 08:25:00'),
(7, 8, 3, 'PHQ-9', '{"1":0,"2":1,"3":0,"4":1,"5":0,"6":0,"7":1,"8":0,"9":0}', 3, '{"academic_load":30,"time_anxiety":26,"self_efficacy":82,"somatic_symptom":22,"social_support":80}', '情绪状态良好', 0, 0, '早期准备阶段情绪稳定，生活与复习平衡度较高。', '继续保持轻松而有规律的积累节奏。', 135, '2026-12-21 18:45:00'),
(8, 9, 2, 'GAD-7', '{"1":1,"2":1,"3":1,"4":0,"5":1,"6":0,"7":0}', 4, '{"academic_load":35,"time_anxiety":33,"self_efficacy":72,"somatic_symptom":24,"social_support":74}', '焦虑处于正常范围', 0, 0, '目前焦虑感较低，适应早期备考节奏较快。', '建议定期每两周复测一次以跟踪状态变化。', 98, '2026-12-19 16:00:00'),
(9, 10, 3, 'PHQ-9', '{"1":2,"2":3,"3":3,"4":2,"5":1,"6":3,"7":2,"8":1,"9":1}', 18, '{"academic_load":85,"time_anxiety":88,"self_efficacy":25,"somatic_symptom":82,"social_support":30}', '中重度/重度抑郁高危', 3, 1, 'PHQ-9 总分偏高且第 9 题命中安全关爱筛查项，触发高危一票否决保护机制。', '请立刻与专业心理咨询师联系或拨打 24 小时心理援助热线 12356，您并不孤单。', 162, '2026-12-23 23:10:00'),
(10, 5, 2, 'GAD-7', '{"1":1,"2":1,"3":2,"4":1,"5":1,"6":1,"7":0}', 7, '{"academic_load":50,"time_anxiety":58,"self_efficacy":60,"somatic_symptom":46,"social_support":65}', '轻度焦虑关注', 1, 0, '近期对行测提速有所担忧，轻度焦虑属于正常备考提示。', '尝试拆分错题专题，每日限定复盘时长。', 106, '2026-12-23 20:50:00');

-- 10. 每日情绪与压力自评打卡（10 条演示数据，展现张明远近 5 天压力爬坡轨迹）
INSERT INTO `daily_checkin` (`user_id`, `checkin_date`, `stress_score`, `mood_tag`, `energy_score`, `somatic_symptoms_json`, `trigger_event`, `mood_diary`) VALUES
(4, '2026-12-20', 6, '紧张', 6, '["疲惫"]', '政治背诵进度偏慢', '今天背完马原还是感觉容易混，晚上翻来覆去想了挺久。'),
(4, '2026-12-21', 7, '焦虑', 5, '["失眠","疲惫"]', '专业课模考卡壳', '下午模考大题卡了二十分钟，心态有点崩，回宿舍不想说话。'),
(4, '2026-12-22', 8, '烦躁', 4, '["失眠","头晕"]', '二战对比压力', '看到同学都定好去向了，自己还没把握，晚上两点多才睡着。'),
(4, '2026-12-23', 8, '焦虑', 4, '["失眠","心悸","疲惫"]', '距初试不足3天', '做最后一套预测卷心里咚咚跳，手心有点冒汗，希望能稳住。'),
(4, '2026-12-24', 9, '紧绷', 3, '["失眠","心悸","胃部不适"]', '考前冲刺失眠', '凌晨三点醒来再没睡着，脑子里一直在过公式，想找老师聊聊缓解一下。'),
(5, '2026-12-23', 6, '平稳', 6, '["肩颈酸痛"]', '行测资料分析提速慢', '速度比昨天快了两分钟，继续保持，不要太着急。'),
(6, '2026-12-22', 3, '充实', 8, '[]', '完成一周计划复盘', '早睡早起状态不错，英语阅读正确率稳步上升。'),
(7, '2026-12-24', 9, '低落', 2, '["失眠","心悸","头晕"]', '省考/国考连轴冲刺', '感觉所有题都像没背过一样，心里发慌，很怕再次落榜。'),
(8, '2026-12-21', 4, '平静', 8, '[]', '制定年度复习计划', '刚启动不久，每天按部就班，晚饭后去操场走了三圈很舒服。'),
(10, '2026-12-23', 10, '低落', 2, '["失眠","心悸","食欲不振"]', '严重自责与无助感', '熬夜到凌晨四点，觉得自己辜负了家里人的期待，整个人快撑不住了。');

-- 11. 备考作息与模考数据（8 条演示数据）
INSERT INTO `study_sleep_log` (`user_id`, `log_date`, `study_hours`, `sleep_hours`, `bed_time`, `wake_time`, `regularity_score`, `mock_subject`, `mock_score`, `mock_delta`, `data_source`) VALUES
(4, '2026-12-21', 11.5, 5.5, '01:30', '07:00', 52, '数学二', 92.0, -14.0, 'manual'),
(4, '2026-12-22', 12.0, 5.0, '02:10', '07:10', 46, '英语二', 66.5, -5.5, 'manual'),
(4, '2026-12-23', 10.5, 4.8, '02:30', '07:18', 42, '专业课', 108.0, -8.0, 'manual'),
(5, '2026-12-23', 8.5, 7.0, '23:30', '06:30', 78, '行测', 68.5, 2.5, 'manual'),
(6, '2026-12-22', 8.0, 7.5, '23:00', '06:30', 88, '英语一', 71.0, 4.0, 'manual'),
(7, '2026-12-24', 12.5, 4.5, '02:40', '07:10', 38, '申论', 56.0, -12.0, 'manual'),
(8, '2026-12-21', 5.5, 8.0, '22:50', '06:50', 92, NULL, NULL, NULL, 'manual'),
(10, '2026-12-23', 13.0, 4.0, '03:30', '07:30', 30, '专业课', 84.0, -18.0, 'manual');

-- 12. 五维压力画像快照（7 名考生各 1 条 + 主账号历史快照，支撑雷达图与大屏聚合）
INSERT INTO `user_stress_profile` (`user_id`, `snapshot_date`, `dim_academic_load`, `dim_time_anxiety`, `dim_self_efficacy`, `dim_somatic_symptom`, `dim_social_support`, `overall_score`, `warning_level`, `matched_tags_json`, `summary_note`) VALUES
(4, '2026-12-17', 68.00, 62.00, 56.00, 45.00, 58.00, 61.20, 1, '["连续压力爬坡"]', '一周前处于轻度关注阶段，作息尚能维持在 6.5 小时以上。'),
(4, '2026-12-24', 84.00, 82.00, 36.00, 76.00, 44.00, 78.60, 2, '["重度学业超负荷","冲刺期时间焦虑","连续压力爬坡","模考成绩震荡敏感"]', '冲刺期负荷与时间焦虑显著攀升，伴随睡眠缩减与模考波动，已触发橙色中度预警并提供咨询预约引导。'),
(5, '2026-12-23', 58.00, 56.00, 59.00, 48.00, 68.00, 61.80, 1, '["自我效能感滑坡"]', '整体可控，轻度担心行测提速，保持节奏与复盘即可。'),
(6, '2026-12-22', 38.00, 34.00, 76.00, 26.00, 78.00, 35.40, 0, '["作息稳健型","积极调适型"]', '学习作息均衡、自我效能感稳健，是健康备考的良好样本。'),
(7, '2026-12-24', 88.00, 91.00, 32.00, 86.00, 38.00, 86.40, 3, '["冲刺期时间焦虑","躯体化失眠高发","模考成绩震荡敏感"]', '综合压力指数越过 85 分阈值，已触发红色高危预警并置顶派发至咨询师。'),
(8, '2026-12-21', 32.00, 28.00, 82.00, 20.00, 80.00, 28.60, 0, '["作息稳健型","积极调适型"]', '早期备考节奏轻盈健康，社会支持充足。'),
(9, '2026-12-23', 42.00, 39.00, 70.00, 30.00, 72.00, 42.00, 0, '["作息稳健型"]', '心态平稳，继续按周复盘保持即可。'),
(10, '2026-12-23', 90.00, 92.00, 24.00, 88.00, 28.00, 92.80, 3, '["危机筛查重点关爱","躯体化失眠高发","备考社交孤立"]', 'PHQ-9 第9题命中一票否决危机规则，已紧急上报并开启多方协同转介。');

-- 13. 心理预警工单（6 条覆盖完整状态机）
INSERT INTO `warning_ticket` (`id`, `ticket_no`, `student_id`, `counselor_id`, `warning_level`, `trigger_source`, `trigger_reason`, `trigger_score`, `status`, `priority`, `due_at`, `closed_at`, `created_at`) VALUES
(1, 'WT20261224001', 10, 2, 3, 'crisis_item', 'PHQ-9 总分 18 分且第 9 题危机筛查项命中，触发高危一票否决规则', 92.80, 6, 4, '2026-12-24 02:00:00', '2026-12-24 10:30:00', '2026-12-23 23:12:00'),
(2, 'WT20261224002', 7, 2, 3, 'assessment', 'GAD-7 重度焦虑（16分）+ PHQ-9（17分），综合压力指数 86.4 分', 86.40, 2, 4, '2026-12-24 12:00:00', NULL, '2026-12-24 08:26:00'),
(3, 'WT20261224003', 4, 2, 2, 'checkin_window', '连续 5 天主观压力评分攀升（6→9分），且 PSS-10 达 26 分中度预警', 78.60, 1, 3, '2026-12-25 10:00:00', NULL, '2026-12-24 09:52:00'),
(4, 'WT20261223004', 5, 3, 1, 'checkin_window', '考公中期复习阶段出现轻度情绪关注信号（综合压力指数 61.8 分）', 61.80, 3, 2, '2026-12-26 18:00:00', NULL, '2026-12-23 20:55:00'),
(5, 'WT20261220005', 6, NULL, 2, 'manual', '历史演示：往期模考滑坡曾触发橙色预警，经干预评估已结案（此处用于展示待派发前/已结案状态）', 76.20, 5, 2, '2026-12-21 12:00:00', '2026-12-22 16:00:00', '2026-12-20 11:00:00'),
(6, 'WT20261224006', 9, NULL, 1, 'manual', '待派发演示工单：系统检测到早期阶段偶发熬夜，等待管理员或咨询师认领回访', 60.50, 0, 1, '2026-12-27 18:00:00', NULL, '2026-12-24 11:10:00');

-- 14. 咨询师排班时段（4 条）
INSERT INTO `counselor_schedule` (`id`, `counselor_id`, `schedule_date`, `start_time`, `end_time`, `consult_mode`, `location`, `max_quota`, `booked_count`, `status`) VALUES
(1, 2, '2026-12-24', '14:00', '15:00', 'offline', '大学生心理健康中心 203 室', 1, 1, 2),
(2, 2, '2026-12-24', '16:00', '17:00', 'online', '加密语音咨询室 #203', 1, 1, 2),
(3, 2, '2026-12-25', '09:30', '10:30', 'offline', '大学生心理健康中心 203 室', 2, 0, 1),
(4, 3, '2026-12-25', '15:00', '16:00', 'online', '加密语音咨询室 #108', 2, 1, 1);

-- 15. 咨询预约记录（3 条）
INSERT INTO `appointment_record` (`id`, `student_id`, `counselor_id`, `schedule_id`, `ticket_id`, `status`, `student_note`, `cancel_reason`) VALUES
(1, 7, 2, 1, 2, 1, '考前心慌失眠很严重，想请林老师帮我稳住情绪。', NULL),
(2, 4, 2, 2, 3, 0, '考研最后两天睡不着，做题老分神，想预约线上沟通。', NULL),
(3, 5, 3, 4, 4, 1, '行测模考遇瓶颈期，希望能调整下复习节奏心态。', NULL);

-- 16. 干预过程记录与闭环跟踪（3 条）
INSERT INTO `intervention_record` (`ticket_id`, `counselor_id`, `intervention_mode`, `summary`, `reassess_level`, `conclusion`, `next_followup_at`) VALUES
(1, 2, 'phone', '第一时间致电完成安全评估与情绪稳固，确认考生当前人身安全，已同步征得协助并启动危机上报与校外专科医疗机构联动转介。', 3, 'refer', '2026-12-24 18:00:00'),
(2, 2, 'phone', '完成初步电话关爱，指导使用 4-7-8 腹式呼吸与短暂离开自习室散步降温，已确认今日下午 14:00 线下面谈。', 3, 'continue', '2026-12-25 10:00:00'),
(5, 2, 'offline', '复盘模考失利归因偏差，通过 CBT 思维记录表重建备考掌控感，复测 PSS-10 降至 11 分平稳区间。', 0, 'close', NULL);

-- 17. 危机事件上报与转介联动记录（1 条）
INSERT INTO `crisis_referral` (`ticket_id`, `reporter_id`, `crisis_level`, `reason_detail`, `emergency_contact_notified`, `referral_target`, `referral_status`, `coordination_note`) VALUES
(1, 2, 3, '考生 PHQ-9 第9题命中且伴随连续严重失眠与强烈无助感，符合高校心理危机一级响应条件，已完成首次安全稳固。', 1, '市级精神卫生中心心理危机干预绿色通道', 2, '2026-12-24 09:40 已联系辅导员与紧急联系人到校陪护，10:30 已完成专业机构首诊衔接。');

-- 18. 干预资源与自助调适课程（6 条，含全国心理援助热线）
INSERT INTO `resource_item` (`id`, `title`, `resource_type`, `category`, `summary`, `content`, `media_url`, `duration_minutes`, `bind_tags_json`, `is_published`, `view_count`) VALUES
(1, '考前 4-7-8 腹式呼吸快速降温引导', 'audio', '正念呼吸', '吸气 4 秒、屏息 7 秒、呼气 8 秒，快速降低交感神经兴奋度与考前心悸。', '找一个舒适坐姿，双肩放松。鼻吸气 4 秒感受腹部隆起；轻柔屏息 7 秒；口呼气 8 秒像吹熄蜡烛般缓慢呼出。重复 4 个循环。', NULL, 5, '["tag_sprint_time_anxiety","tag_sleep_disruption"]', 1, 326),
(2, '渐进式肌肉放松（PMR）助眠练习', 'audio', '肌肉放松', '睡前逐一收紧再释放肩颈、手臂、腿部肌群，缓解备考久坐与失眠。', '按照双拳—双臂—耸肩—面部—腰腹—双腿的顺序，每组肌肉轻度绷紧 5 秒后彻底松开 15 秒，体会温暖沉重感。', NULL, 12, '["tag_sleep_disruption","tag_study_overload"]', 1, 218),
(3, '打破“一战失败就全完了”的灾难化思维', 'article', '认知重构', '用 CBT 认知重构三步法识别考公考研备考中的绝对化信念。', '第一步：捕捉自动负性想法；第二步：寻找反证与中性客观解释；第三步：写出一条更温和、更有行动力的替代陈述。', NULL, 6, '["tag_low_efficacy","tag_mock_fluctuation"]', 1, 412),
(4, '考场 3 分钟脱敏锚定练习', 'exercise', '考前脱敏', '提前在安全环境中模拟开考心跳加速场景，学会把注意力拉回笔尖与当下。', '闭眼想象拿到试卷的一刻，若感到心跳变快，默数教室里看到的 5 样物品、听到的 4 种声音、触碰到的 3 种质感。', NULL, 3, '["tag_sprint_time_anxiety"]', 1, 189),
(5, '全国统一心理援助热线 12356 / 希望24热线', 'hotline', '援助热线', '若您正在经历难以独自承受的痛苦或危机，请随时拨打免费专业援助热线。', '全国统一心理援助热线：12356（24小时）；希望24热线：400-161-9995（24小时）；北京心理危机研究与干预中心：010-82951332。非医疗诊断替代，紧急生命危险请立即拨打 120 或 110。', NULL, 0, '["tag_crisis_alert"]', 1, 560),
(6, '备考长期独处如何重建低耗社交支持', 'article', '社会支持', '分享不耗能的 10 分钟亲友联结与研友打卡方式，减少闭关孤立感。', '每天不必长聊，只需给家人或朋友发一句今日生活小事，或晚饭后与同学并肩散步 15 分钟，就能有效缓冲孤独压力。', NULL, 5, '["tag_social_isolation"]', 1, 145);

-- 19. 放松练习打卡记录（2 条）
INSERT INTO `resource_practice_log` (`user_id`, `resource_id`, `completed_minutes`, `mood_after_score`, `note`) VALUES
(4, 1, 5, 7, '睡前跟着做了四轮，心跳确实慢了一点。'),
(5, 3, 6, 8, '写完替代想法后感觉没那么纠结这次行测分数了。');

-- 20. 消息提醒与关爱推送（5 条）
INSERT INTO `notification_message` (`user_id`, `msg_type`, `title`, `content`, `is_read`, `related_biz_type`, `related_biz_id`) VALUES
(4, 'warning_care', '一份给冲刺期你的温暖提醒', '我们留意到你近期压力评分持续上升，辛苦了。你随时可以在“咨询预约”中选择方便的时间与林老师聊聊，也可以先试试 5 分钟呼吸放松。', 0, 'warning_ticket', 3),
(4, 'push_article', '为你推荐：考前 4-7-8 腹式呼吸练习', '结合你近期的作息与情绪记录，推荐在睡前花 5 分钟做一组呼吸放松，帮助身体尽快降温入睡。', 0, 'resource_item', 1),
(5, 'appointment', '咨询预约已确认提醒', '你预约的陈老师线上语音咨询（2026-12-25 15:00-16:00）已确认，届时请保持网络畅通。', 1, 'appointment_record', 3),
(2, 'ticket_task', '新的橙色中度预警工单待认领', '工单 WT20261224003 已进入你的待认领队列，请在 2026-12-25 10:00 前完成首次关怀响应。', 0, 'warning_ticket', 3),
(2, 'ticket_task', '高危危机工单已完成协同转介', '工单 WT20261224001 的转介记录已归档，请按计划于今日 18:00 完成后续回访登记。', 1, 'crisis_referral', 1);

-- 21. 系统操作审计日志（4 条，记录敏感操作与规则变更快照）
INSERT INTO `audit_log` (`operator_id`, `operator_username`, `operator_role`, `module_name`, `action_type`, `target_table`, `target_id`, `request_path`, `client_ip`, `detail_json`, `is_high_risk`, `created_at`) VALUES
(1, 'admin', 'admin', '策略配置', 'update_rule', 'warning_rule', 'RULE_RED_CRISIS', '/api/v1/admin/warning-rules/4', '127.0.0.1', '{"field":"is_veto_rule","before":0,"after":1,"note":"启用 PHQ-9 第9题一票否决危机熔断"}', 1, '2026-12-20 10:00:00'),
(2, 'counselor', 'counselor', '危机转介', 'create_referral', 'crisis_referral', '1', '/api/v1/crisis-referrals', '127.0.0.1', '{"ticket_no":"WT20261224001","student_masked":"欧阳*","referral_status":2}', 1, '2026-12-24 10:30:00'),
(2, 'counselor', 'counselor', '隐私脱敏', 'view_sensitive', 'warning_ticket', '3', '/api/v1/demo/counselor/tickets', '127.0.0.1', '{"student_masked":"张*","privacy_level":1,"warning_level":2,"unmasked":true}', 1, '2026-12-24 10:45:00'),
(1, 'admin', 'admin', '态势看板', 'view_overview', 'user_stress_profile', 'aggregate', '/api/v1/demo/admin/overview', '127.0.0.1', '{"mode":"aggregate_only","contains_pii":false}', 0, '2026-12-24 11:00:00');

-- 22. 五维压力画像默认评分模型配置
INSERT INTO `scoring_model_config` (
  `model_code`, `model_name`, `weight_load`, `weight_time`, `weight_efficacy`, `weight_soma`, `weight_support`,
  `scale_blend_ratio`, `behavior_blend_ratio`, `formula_note`, `is_active`
) VALUES (
  'DEFAULT_PROFILE_MODEL',
  '考公考研五维加权融合压力模型 v1.0',
  0.25, 0.25, 0.20, 0.15, 0.15,
  0.55, 0.45,
  '综合压力指数 = w_load*学业负荷 + w_time*时间焦虑 + w_efficacy*(100-自我效能) + w_soma*躯体症状 + w_support*(100-社会支持)，其中五维分值由主观量表(55%)与近7天打卡/作息/模考行为(45%)融合归一化得到。',
  1
);

SET FOREIGN_KEY_CHECKS = 1;
