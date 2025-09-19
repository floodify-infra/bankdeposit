CREATE TABLE `_accounts_2025-06-13-08-58-36` ( 
  `id` INT NOT NULL,
  `username` VARCHAR(50) NULL,
  `account_name` VARCHAR(50) NULL,
  `is_active` INT NULL DEFAULT 1 ,
  `ayrshare_profile_key` VARCHAR(50) NULL,
  `niche` VARCHAR(50) NULL,
  `artist_id` INT NULL,
  `tiktok` INT NULL,
  `youtube` INT NULL,
  `instagram` INT NULL,
  `image_url` VARCHAR(500) NULL,
  `ayrshare_title` VARCHAR(255) NULL,
  `niche_id` INT NULL,
  `post_profile_group_id` INT NULL,
  `followers` INT NULL,
  `account_url` VARCHAR(500) NULL,
  `created_at` DATETIME NULL,
  `avatar_id` INT NULL,
  `is_creator` INT NULL,
  `platform_user_id` VARCHAR(100) NULL COMMENT 'TikTok\'s unique user identifier' ,
  `access_token` VARCHAR(1000) NULL COMMENT 'OAuth access token for API calls' ,
  `refresh_token` VARCHAR(1000) NULL COMMENT 'OAuth refresh token' ,
  `access_token_expires_at` DATETIME NULL COMMENT 'UTC time when access token expires' ,
  `refresh_token_expires_at` DATETIME NULL COMMENT 'UTC time when refresh token expires' ,
  `influencer_id` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `_posts_2025-02-28-10-42-23` ( 
  `id` VARCHAR(25) NOT NULL,
  `account_id` INT NULL,
  `song_id` INT NULL,
  `artist_id` INT NULL,
  `edit_id` INT NULL,
  `title` VARCHAR(255) NULL,
  `publish_datetime` DATETIME NULL,
  `real_datetime` DATETIME NULL,
  `tiktok_video_id` VARCHAR(25) NULL,
  `youtube_video_id` VARCHAR(25) NULL,
  `instagram_video_id` VARCHAR(25) NULL,
  `instagram_web_id` VARCHAR(25) NULL,
  `account_schedule_id` INT NULL,
  `account_rental_id` INT NULL,
  `account_schedule_new_id` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `account_edit_profile_comp_layers` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `edit_profile_id` INT NULL,
  `tag_id` INT NULL,
  `layer_id` INT NULL,
  `is_visualizer` INT NULL DEFAULT 0 ,
  `visualizer_average_cut_time` FLOAT NULL DEFAULT 1 ,
  `vfx_group_id` INT NULL,
  `start_with_force_duration` INT NULL DEFAULT 0 ,
  `is_gen` INT NULL DEFAULT 0 ,
  `visualizer_pct` FLOAT NULL DEFAULT 1 ,
  `visualizer_first_tag_id` INT NULL,
  `end_on_beat_drop` INT NULL DEFAULT 0 ,
  `shift_on_first_tag` INT NULL,
  `duck_enabled_audio` INT NULL DEFAULT -15 ,
  `text_first_tag_id` INT NULL,
  `text_first_tag_duration` INT NULL DEFAULT 0 ,
  `wait_until_beat_drop` INT NULL DEFAULT 0 ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `account_edit_profile_samples` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `account_edit_profile_id` INT NULL,
  `sample_url` VARCHAR(255) NULL,
  `timestamp` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_account_edit_profile_samples_sample_url` UNIQUE (`sample_url`)
)
ENGINE = InnoDB;
CREATE TABLE `account_edit_profiles` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(250) NULL,
  `main_comp_id` INT NULL,
  `account_id` INT NULL,
  `is_active` INT NULL,
  `num_in_queue` INT NULL,
  `artist_id` INT NULL,
  `max_front_cut` FLOAT NULL DEFAULT 0 ,
  `max_end_cut` FLOAT NULL DEFAULT 0 ,
  `is_external` INT NULL DEFAULT 0 ,
  `choose_random_video` INT NULL DEFAULT 1 ,
  `choose_random_overlay` INT NULL DEFAULT 1 ,
  `video_likelihood_strength` FLOAT NULL DEFAULT 1 ,
  `overlay_likelihood_strength` FLOAT NULL DEFAULT 1 ,
  `min_clips` INT NULL DEFAULT 1 ,
  `max_clips` INT NULL DEFAULT 1 ,
  `processor_id` INT NULL DEFAULT 1 ,
  `is_music_video` INT NULL DEFAULT 0 ,
  `is_template` INT NULL DEFAULT 0 ,
  `is_lyric_video` INT NULL DEFAULT 0 ,
  `is_repost` INT NULL DEFAULT 0 ,
  `key` VARCHAR(255) NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_account_edit_profiles_name` UNIQUE (`name`)
)
ENGINE = InnoDB;
CREATE TABLE `account_edit_queue` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `account_id` INT NULL,
  `edit_id` INT NULL,
  `rental_id` INT NULL,
  `schedule_id` INT NULL,
  `queued` INT NULL,
  `trashed` INT NULL,
  `posted` INT NULL,
  `processor_id` INT NULL,
  `job_id` VARCHAR(255) NULL,
  `rendered` INT NULL DEFAULT 0 ,
  `created_at` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `account_followers` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `stat_group` INT NULL,
  `account_id` INT NULL,
  `follower_ct` INT NULL,
  `get_datetime` DATETIME NULL,
  `stat_date` DATE NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_account_followers_stat_group_account_id` UNIQUE (`stat_group`, `account_id`)
)
ENGINE = InnoDB;
CREATE TABLE `account_niches` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `account_id` INT NULL,
  `niche_id` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `account_post_profile_groups` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `account_id` INT NULL,
  `group_id` INT NULL,
  `publish_time` TIME NULL,
  `title` VARCHAR(255) NULL,
  `is_active` INT NULL DEFAULT 1 ,
  `p_post` FLOAT NULL DEFAULT 1 ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `account_rentals` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `account_id` INT NULL,
  `buyer_id` INT NULL,
  `scheduled_date` DATE NULL,
  `listing_id` INT NULL,
  `tag_id` INT NULL,
  `campaign_id` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_account_rentals_account_id_scheduled_date` UNIQUE (`account_id`, `scheduled_date`)
)
ENGINE = InnoDB;
CREATE TABLE `account_schedules` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `account_id` INT NULL,
  `post_profile_group_id` INT NULL,
  `timeslot_id` INT NULL,
  `is_active` INT NULL,
  `post_time` TIME NULL,
  `p_post` FLOAT NULL DEFAULT 1 ,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_rental_post_schedules_account_id_publish_time_id` UNIQUE (`account_id`, `timeslot_id`)
)
ENGINE = InnoDB;
CREATE TABLE `account_schedules_new` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `account_id` INT NULL,
  `timeslot` VARCHAR(8) NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_account_schedules_new_account_id_timeslot` UNIQUE (`account_id`, `timeslot`)
)
ENGINE = InnoDB;
CREATE TABLE `accounts` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `username` VARCHAR(50) NULL,
  `account_name` VARCHAR(50) NULL,
  `is_active` INT NULL DEFAULT 1 ,
  `ayrshare_profile_key` VARCHAR(50) NULL,
  `niche` VARCHAR(50) NULL,
  `artist_id` INT NULL,
  `tiktok` INT NULL,
  `youtube` INT NULL,
  `instagram` INT NULL,
  `image_url` VARCHAR(500) NULL,
  `ayrshare_title` VARCHAR(255) NULL,
  `niche_id` INT NULL,
  `post_profile_group_id` INT NULL,
  `followers` INT NULL,
  `account_url` VARCHAR(500) NULL,
  `created_at` DATETIME NULL,
  `avatar_id` INT NULL,
  `is_creator` INT NULL,
  `platform_user_id` VARCHAR(100) NULL COMMENT 'TikTok\'s unique user identifier' ,
  `access_token` VARCHAR(1000) NULL COMMENT 'OAuth access token for API calls' ,
  `refresh_token` VARCHAR(1000) NULL COMMENT 'OAuth refresh token' ,
  `access_token_expires_at` DATETIME NULL COMMENT 'UTC time when access token expires' ,
  `refresh_token_expires_at` DATETIME NULL COMMENT 'UTC time when refresh token expires' ,
  `influencer_id` INT NULL,
  `bundle_social_team_id` VARCHAR(255) NULL,
  `bundle_social_team_name` VARCHAR(255) NULL,
  `is_manual` TINYINT NULL,
  `updated_at` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
  `manual_lock` INT NULL DEFAULT 0 ,
  `is_flagged` TINYINT NULL DEFAULT 0 ,
  `flag_reason` VARCHAR(255) NULL,
  `ip_address` VARCHAR(45) NULL,
  `country_code` VARCHAR(2) NULL,
  `overlay_id` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `artist_nicknames` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `artist_id` INT NULL,
  `nickname` VARCHAR(50) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `artist_passwords` ( 
  `artist_id` INT NOT NULL,
  `password` VARCHAR(255) NOT NULL,
   PRIMARY KEY (`artist_id`)
)
ENGINE = InnoDB;
CREATE TABLE `artist_similar` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `artist_id` INT NOT NULL,
  `artist` VARCHAR(50) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `artists` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(50) NOT NULL,
  `is_active` INT NULL DEFAULT 1 ,
  `is_OD` INT NULL DEFAULT 0 ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `avatars` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(255) NOT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `bundle_social_queue_status` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `distribution_id` VARCHAR(36) NULL,
  `temporary_id` VARCHAR(100) NULL,
  `payload` TEXT NULL,
  `headers` TEXT NULL,
  `actual_post_id` VARCHAR(100) NULL,
  `status` ENUM('queued','processing','completed','failed') NOT NULL DEFAULT 'queued' ,
  `attempts` INT NOT NULL DEFAULT 0 ,
  `error_message` TEXT NULL,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
  `updated_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `campaign_budgets` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `campaign_id` INT NULL,
  `spend_date` DATE NULL,
  `budget` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `campaign_captions` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `campaign_id` INT NOT NULL,
  `text` VARCHAR(1000) NOT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `campaign_ideas` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `campaign_id` INT NULL,
  `video_idea` VARCHAR(5000) NULL,
  `is_lipsync` INT NULL,
  `is_story` INT NULL,
  `is_active` INT NULL DEFAULT 1 ,
  `is_faceless` INT NULL,
  `is_reaction` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `campaign_references` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `campaign_id` INT NULL,
  `reference_link` VARCHAR(1000) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `campaigns` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(255) NULL,
  `user_id` INT NULL,
  `description` VARCHAR(1000) NULL,
  `artist_id` INT NULL,
  `song_id` INT NULL,
  `tag_id` INT NULL,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
  `is_active` INT NULL DEFAULT 1 ,
  `ai_captions` INT NULL DEFAULT 1 ,
  `ai_hooks` INT NULL DEFAULT 1 ,
  `sound_link` VARCHAR(1000) NULL,
  `use_lipsync` INT NULL DEFAULT 1 ,
  `use_story` INT NULL DEFAULT 1 ,
  `daily_token_budget` INT NULL,
  `niche_id` INT NULL,
  `manual_posts` INT NOT NULL DEFAULT 0 ,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_campaigns_name_user_id` UNIQUE (`name`, `user_id`)
)
ENGINE = InnoDB;
CREATE TABLE `captions` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `campaign_id` INT NOT NULL,
  `text` TEXT NOT NULL,
  `is_active` INT NULL DEFAULT 1 ,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `chatbot_conversation_history` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `artist_id` INT NOT NULL,
  `timestamp` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
  `is_user` INT NULL,
  `chat_text` VARCHAR(5000) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `clipping_queue` ( 
  `id` VARCHAR(64) NOT NULL,
  `user_id` INT NULL,
  `blob_link` VARCHAR(255) NULL,
  `status` VARCHAR(64) NULL,
  `name` VARCHAR(255) NULL,
  `timestamp` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_clipping_queue_blob_link` UNIQUE (`blob_link`)
)
ENGINE = InnoDB;
CREATE TABLE `daily_followers` ( 
  `my_row_id` BIGINT UNSIGNED AUTO_INCREMENT NOT NULL,
  `account_id` INT NULL,
  `artist_id` INT NULL,
  `day` DATE NULL,
  `follower_ct` INT NULL,
   PRIMARY KEY (`my_row_id`)
)
ENGINE = InnoDB;
CREATE TABLE `distribution_logs` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `post_profile_group_id` INT NULL,
  `account_rental_id` INT NULL,
  `account_schedule_id` INT NULL,
  `scheduled_date` DATE NULL,
  `timeslot` VARCHAR(8) NULL,
  `account_schedule_is_active` INT NULL,
  `tiktok` INT NULL,
  `instagram` INT NULL,
  `youtube` INT NULL,
  `account_id` INT NULL,
  `status` VARCHAR(500) NULL,
  `user_id` INT NULL,
  `is_success` INT NULL,
  `processor_id` INT NULL,
  `timestamp` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
  `account_schedule_new_id` INT NULL,
  `error_message` VARCHAR(500) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `earning_rules` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `rule_name` VARCHAR(250) NOT NULL,
  `is_active` TINYINT NOT NULL DEFAULT 1 ,
  `effective_from` TIMESTAMP NOT NULL,
  `effective_until` TIMESTAMP NULL COMMENT 'NULL means "until further notice"' ,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB
COMMENT = 'Stores version-controlled earnings rules with effective dates';
CREATE TABLE `earning_rules_details` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `rule_id` INT NOT NULL,
  `platform` ENUM('TT','IG','YT','ALL') NOT NULL,
  `post_type` ENUM('MANUAL','AUTOMATIC','BOTH') NOT NULL,
  `is_first_post` TINYINT NOT NULL DEFAULT 0  COMMENT 'True for first post bonuses' ,
  `min_views` INT NOT NULL,
  `max_views` INT NULL COMMENT 'NULL means there is no next threshold' ,
  `value_in_cents` INT NOT NULL COMMENT 'Base amount in cents (50 = $0.50)' ,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB
COMMENT = 'Stores specific earning thresholds and rates for each earning rule';
CREATE TABLE `edit_layers` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `edit_id` INT NULL,
  `account_id` INT NULL,
  `main_comp_id` INT NULL,
  `layer_index` INT NULL,
  `start_time` FLOAT NULL,
  `in_point` FLOAT NULL,
  `out_point` FLOAT NULL,
  `scale_x` INT NULL,
  `video_id` INT NULL,
  `overlay_id` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `edit_profile_template_comp_layers` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `edit_profile_id` INT NULL,
  `tag_id` INT NULL,
  `layer_id` INT NULL,
  `is_visualizer` INT NULL DEFAULT 0 ,
  `visualizer_average_cut_time` FLOAT NULL DEFAULT 1 ,
  `vfx_group_id` INT NULL,
  `start_with_force_duration` INT NULL DEFAULT 0 ,
  `is_gen` INT NULL DEFAULT 0 ,
  `visualizer_pct` FLOAT NULL DEFAULT 1 ,
  `visualizer_first_tag_id` INT NULL,
  `end_on_beat_drop` INT NULL DEFAULT 0 ,
  `shift_on_first_tag` INT NULL,
  `duck_enabled_audio` INT NULL DEFAULT -15 ,
  `text_first_tag_id` INT NULL,
  `text_first_tag_duration` INT NULL DEFAULT 0 ,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_edit_profile_template_comp_layers_edit_profile_id_layer_id` UNIQUE (`edit_profile_id`, `layer_id`)
)
ENGINE = InnoDB;
CREATE TABLE `edit_profile_templates` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(250) NULL,
  `main_comp_id` INT NULL,
  `max_front_cut` FLOAT NULL DEFAULT 0 ,
  `max_end_cut` FLOAT NULL DEFAULT 0 ,
  `is_external` INT NULL DEFAULT 0 ,
  `choose_random_video` INT NULL DEFAULT 1 ,
  `choose_random_overlay` INT NULL DEFAULT 1 ,
  `video_likelihood_strength` FLOAT NULL DEFAULT 1 ,
  `overlay_likelihood_strength` FLOAT NULL DEFAULT 1 ,
  `min_clips` INT NULL DEFAULT 1 ,
  `max_clips` INT NULL DEFAULT 1 ,
  `is_music_video` INT NULL DEFAULT 0 ,
  `preview_url` VARCHAR(250) NULL,
  `instructions` VARCHAR(250) NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_edit_profile_templates_name` UNIQUE (`name`)
)
ENGINE = InnoDB;
CREATE TABLE `edit_statuses` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `edit_id` INT NULL,
  `account_id` INT NULL,
  `account_edit_profile_id` INT NULL,
  `queued` INT NULL DEFAULT 0 ,
  `posted` INT NULL DEFAULT 0 ,
  `trashed` INT NULL DEFAULT 0 ,
  `tiktoked` INT NULL DEFAULT 0 ,
  `processor_id` INT NULL,
  `rendered` INT NULL,
  `job_id` VARCHAR(255) NULL,
  `created_at` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `edits` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `comp_name` VARCHAR(255) NULL,
  `account_edit_profile_id` INT NULL,
  `artist_id` INT NULL,
  `song_id` INT NULL,
  `title_text` VARCHAR(255) NULL,
  `duplicate_id` INT NULL,
  `is_external` INT NULL DEFAULT 0 ,
  `hashtags` VARCHAR(255) NULL,
  `caption` VARCHAR(255) NULL,
  `created_datetime` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
  `story_id` INT NULL,
  `manual_post_link` VARCHAR(250) NULL,
  `duration` FLOAT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `gen_objects` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `object` VARCHAR(250) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `gen_prompts` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `tag_id` INT NULL,
  `object_prompt` VARCHAR(1000) NULL,
  `style` VARCHAR(1000) NULL,
  `mood` VARCHAR(1000) NULL,
  `width` INT NULL DEFAULT 1024 ,
  `height` INT NULL DEFAULT 1792 ,
  `file_prefix` VARCHAR(255) NOT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `gen_styles` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `style` VARCHAR(250) NULL,
  `mood` VARCHAR(250) NULL,
  `width` INT NULL DEFAULT 1024 ,
  `height` INT NULL DEFAULT 1792 ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `gen_tags` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `tag_id` INT NULL,
  `style_id` INT NULL,
  `object_id` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_gen_tags_tag_id_style_id_ref_id` UNIQUE (`tag_id`, `style_id`, `object_id`)
)
ENGINE = InnoDB;
CREATE TABLE `genres` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `genre` VARCHAR(255) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `hooks` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `campaign_id` INT NOT NULL,
  `text` TEXT NOT NULL,
  `is_active` INT NULL DEFAULT 1 ,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `influencers` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(100) NULL,
  `gender` VARCHAR(6) NULL,
  `age` INT NULL,
  `ethnicity` VARCHAR(25) NULL,
  `description` VARCHAR(5000) NULL,
  `portrait_url` VARCHAR(500) NULL,
  `created_at` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
  `animal` VARCHAR(25) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `inspiration_overlay_rules` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `ct_starting_assets` INT NULL,
  `ct_edits_factor` FLOAT NULL,
  `same_tag_factor` FLOAT NULL,
  `diff_tag_factor` FLOAT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `inspirations` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(255) NULL,
  `subject_atom` VARCHAR(1000) NULL,
  `setting_atom` VARCHAR(1000) NULL,
  `palette_atom` VARCHAR(1000) NULL,
  `motion_atom` VARCHAR(1000) NULL,
  `perspective_atom` VARCHAR(1000) NULL,
  `texture_atom` VARCHAR(1000) NULL,
  `lighting_atom` VARCHAR(1000) NULL,
  `mood_atom` VARCHAR(1000) NULL,
  `model` VARCHAR(64) NULL,
  `blob_link` VARCHAR(1000) NULL,
  `constant` VARCHAR(64) NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_inspirations_name` UNIQUE (`name`)
)
ENGINE = InnoDB;
CREATE TABLE `listing_images` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `listing_id` INT NULL,
  `image_url` VARCHAR(1000) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `listing_images_history` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `original_image_id` INT NOT NULL,
  `listing_id` INT NOT NULL,
  `image_url` VARCHAR(1000) NOT NULL,
  `action_type` ENUM('added','deleted') NOT NULL,
  `changed_by` INT NOT NULL,
  `changed_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `listings` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `seller_id` INT NULL,
  `account_id` INT NULL,
  `title` VARCHAR(255) NULL,
  `description` VARCHAR(255) NULL,
  `account_type` VARCHAR(10) NULL,
  `created_at` DATETIME NULL,
  `updated_at` DATETIME NULL,
  `book_in_advance` INT NULL,
  `tokens_per_post` INT NULL DEFAULT 1 ,
  `posts_per_day` INT NULL DEFAULT 3 ,
  `is_active` INT NULL DEFAULT 1 ,
  `post_profile_group_id` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_listings_account_id` UNIQUE (`account_id`)
)
ENGINE = InnoDB;
CREATE TABLE `listings_history` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `seller_id` INT NULL,
  `account_id` INT NULL,
  `title` VARCHAR(255) NULL,
  `description` VARCHAR(255) NULL,
  `account_type` VARCHAR(10) NULL,
  `created_at` DATETIME NULL,
  `updated_at` DATETIME NULL,
  `book_in_advance` INT NULL,
  `tokens_per_post` INT NULL DEFAULT 1 ,
  `posts_per_day` INT NULL DEFAULT 3 ,
  `is_active` INT NULL DEFAULT 1 ,
  `listing_id` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `main_comp_layers` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `main_comp_id` INT NOT NULL,
  `comp_id` INT NOT NULL,
  `layer_index` INT NOT NULL,
  `placeholder_id` INT NOT NULL,
  `position_x` FLOAT NULL,
  `position_y` FLOAT NULL,
  `scale_x` FLOAT NULL,
  `scale_y` FLOAT NULL,
  `in_point` FLOAT NULL,
  `out_point` FLOAT NULL,
  `force_duration` INT NULL DEFAULT 0 ,
  `type` VARCHAR(25) NULL,
  `force_same` INT NULL DEFAULT 0 ,
  `is_reactive` INT NULL DEFAULT 1 ,
  `shrink` INT NULL DEFAULT 0 ,
  `opacity` FLOAT NULL DEFAULT 1 ,
  `randomize_scale` INT NULL DEFAULT 0 ,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_main_comp_layers_main_comp_id_comp_id_layer_index` UNIQUE (`main_comp_id`, `comp_id`, `layer_index`),
  CONSTRAINT `UQ_main_comp_layers_main_comp_id_layer_index` UNIQUE (`main_comp_id`, `layer_index`)
)
ENGINE = InnoDB;
CREATE TABLE `main_comps` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(255) NOT NULL,
  `filename` VARCHAR(255) NOT NULL,
  `is_active` INT NULL DEFAULT 1 ,
  `width` INT NULL,
  `height` INT NULL,
  `is_visible` INT NULL DEFAULT 1 ,
  `display_name` VARCHAR(255) NULL,
  `main_comp_name` VARCHAR(255) NULL,
  `is_audio_only` INT NULL,
  `is_video_and_audio` INT NULL,
  `is_lyric_overlay` INT NULL,
  `is_reaction_format` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_comps_name` UNIQUE (`name`)
)
ENGINE = InnoDB;
CREATE TABLE `manual_orders` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `campaign_id` INT NULL,
  `user_id` INT NULL,
  `created_at` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
  `blob_link` VARCHAR(1000) NULL,
  `tiktok_link` VARCHAR(1000) NULL,
  `account_id` INT NULL,
  `updated_at` DATETIME NULL,
  `status` VARCHAR(25) NULL DEFAULT 'WAITING' ,
  `edit_id` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `niche_templates` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `niche_id` INT NULL,
  `template_id` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_niche_templates_niche_id_template_id` UNIQUE (`niche_id`, `template_id`)
)
ENGINE = InnoDB;
CREATE TABLE `niches` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(255) NULL,
  `is_private` INT NULL DEFAULT 0 ,
  `user_id` INT NULL,
  `is_visible_for_buyer` INT NULL DEFAULT 0 ,
  `is_visible_for_seller` INT NULL DEFAULT 0 ,
  `is_video` INT NULL DEFAULT 0 ,
  `is_bobby` INT NULL DEFAULT 0 ,
  `description` VARCHAR(1000) NULL,
  `blob_link` VARCHAR(1000) NULL,
  `unit_price` INT NULL DEFAULT 15 ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `order_accounts` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `account_id` INT NULL,
  `is_logged_in` INT NULL DEFAULT 1 ,
  `phone_code` VARCHAR(4) NULL,
  `stat_date` DATE NULL,
  `is_manual` INT NULL DEFAULT 0 ,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_order_accounts_account_id_stat_date` UNIQUE (`account_id`, `stat_date`)
)
ENGINE = InnoDB;
CREATE TABLE `order_tiktok_diversification_labels` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `order_tiktok_id` INT NOT NULL,
  `label` VARCHAR(255) NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_order_tiktok_diversification_labels_order_tiktok_id_label` UNIQUE (`order_tiktok_id`, `label`)
)
ENGINE = InnoDB;
CREATE TABLE `order_tiktok_information` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `order_tiktok_id` INT NOT NULL,
  `created_time` DATETIME NULL,
  `title` VARCHAR(255) NULL,
  `description` VARCHAR(255) NULL,
  `video_id` VARCHAR(255) NULL,
  `duration` FLOAT NULL,
  `bitrate` INT NULL,
  `definition` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_order_tiktok_information_video_id` UNIQUE (`video_id`)
)
ENGINE = InnoDB;
CREATE TABLE `order_tiktok_statistics` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `order_tiktok_id` INT NOT NULL,
  `get_datetime` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
  `likes_ct` INT NULL,
  `comments_ct` INT NULL,
  `shares_ct` INT NULL,
  `video_views` INT NULL,
  `saves_ct` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `order_tiktok_suggested_tags` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `order_tiktok_id` INT NULL,
  `tag` VARCHAR(255) NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_order_tiktok_suggested_tags_order_tiktok_id_tag` UNIQUE (`order_tiktok_id`, `tag`)
)
ENGINE = InnoDB;
CREATE TABLE `order_tiktoks` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `record_id` VARCHAR(255) NULL,
  `posted_link` VARCHAR(255) NULL,
  `posted_timestamp` DATETIME NULL,
  `agent` VARCHAR(255) NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_order_tiktoks_record_id` UNIQUE (`record_id`),
  CONSTRAINT `UQ_order_tiktoks_posted_link` UNIQUE (`posted_link`)
)
ENGINE = InnoDB;
CREATE TABLE `orders` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `order_id` VARCHAR(50) NULL,
  `account_id` INT NULL,
  `edit_id` INT NULL,
  `video_link` VARCHAR(255) NULL,
  `tiktok_sound_link` VARCHAR(255) NULL,
  `submitted_timestamp` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
  `record_id` VARCHAR(255) NULL,
  `caption` VARCHAR(1000) NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_orders_order_id` UNIQUE (`order_id`),
  CONSTRAINT `UQ_orders_record_id` UNIQUE (`record_id`)
)
ENGINE = InnoDB;
CREATE TABLE `overlay_tags` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `overlay_id` INT NULL,
  `tag_id` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_overlay_tags_overlay_id_tag_id` UNIQUE (`overlay_id`, `tag_id`)
)
ENGINE = InnoDB;
CREATE TABLE `overlay_text` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `overlay_id` INT NOT NULL,
  `text` VARCHAR(255) NOT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `overlays` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(255) NOT NULL,
  `duration` FLOAT NULL,
  `inflection` FLOAT NULL,
  `is_active` INT NULL DEFAULT 1 ,
  `character` VARCHAR(50) NULL DEFAULT '' ,
  `audio_enabled` INT NULL DEFAULT 0 ,
  `start0` INT NULL DEFAULT 0 ,
  `width` INT NULL,
  `height` INT NULL,
  `similar_artist_id` INT NULL,
  `is_image` INT NULL DEFAULT 0 ,
  `force_duration` INT NULL DEFAULT 0 ,
  `uploaded` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
  `ext` VARCHAR(4) NULL,
  `avatar_id` INT NULL,
  `prompt` VARCHAR(5000) NULL,
  `similarity_buffer` FLOAT NULL DEFAULT 0.7 ,
  `inspiration_id` INT NULL,
  `blob_link` VARCHAR(1000) NULL,
  `image_description` VARCHAR(5000) NULL,
  `model` VARCHAR(64) NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_reactive_overlays_name` UNIQUE (`name`)
)
ENGINE = InnoDB;
CREATE TABLE `placeholders` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(255) NULL,
  `filename` VARCHAR(255) NOT NULL,
  `width` INT NULL DEFAULT 1080 ,
  `height` INT NULL DEFAULT 1920 ,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_comp_placeholders_name` UNIQUE (`name`)
)
ENGINE = InnoDB;
CREATE TABLE `post_ai_image_descriptions` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `post_id` VARCHAR(255) NOT NULL,
  `description_text` TEXT NOT NULL,
  `image_index` INT NOT NULL,
  `blob_url` VARCHAR(1000) NULL,
  `song_description` JSON NULL,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
  `updated_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `post_ai_videos` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `post_id` VARCHAR(25) NOT NULL,
  `blob_url` VARCHAR(1000) NOT NULL,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `post_profile_group_captions` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `post_profile_group_id` INT NULL,
  `text` VARCHAR(1000) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `post_profile_group_edit_profiles` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `group_id` INT NULL,
  `aep_id` INT NULL,
  `apply_subtle_transformation` INT NULL DEFAULT 0 ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `post_profile_groups` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(50) NULL,
  `processor_id` INT NULL DEFAULT 12 ,
  `is_manual` INT NULL DEFAULT 0 ,
  `is_processing` INT NULL DEFAULT 0 ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `post_qualification` ( 
  `id` VARCHAR(255) NOT NULL,
  `post_id` VARCHAR(255) NOT NULL,
  `user_id` INT NOT NULL,
  `calculation_date` DATE NOT NULL,
  `is_qualifying` TINYINT NULL DEFAULT 0 ,
  `views` INT NOT NULL DEFAULT 0 ,
  `last_updated` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `post_statistics` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `platform` VARCHAR(25) NULL,
  `post_id` VARCHAR(255) NULL,
  `views` INT NULL,
  `likes` INT NULL,
  `comments` INT NULL,
  `shares` INT NULL,
  `avg_watch_time` FLOAT NULL,
  `fyp_pct` FLOAT NULL,
  `video_duration` FLOAT NULL,
  `stat_date` DATE NULL,
  `followers` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_post_statistics_platform_post_id_stat_date` UNIQUE (`platform`, `post_id`, `stat_date`)
)
ENGINE = InnoDB;
CREATE TABLE `post_statistics_daily` ( 
  `my_row_id` BIGINT UNSIGNED AUTO_INCREMENT NOT NULL,
  `artist_id` DOUBLE NULL,
  `stat_date` DATETIME NULL,
  `TT_views` DOUBLE NULL,
  `TT_comments` DOUBLE NULL,
  `TT_likes` DOUBLE NULL,
  `TT_shares` DOUBLE NULL,
  `IG_views` DOUBLE NULL,
  `IG_comments` DOUBLE NULL,
  `IG_likes` DOUBLE NULL,
  `IG_shares` DOUBLE NULL,
  `YT_views` DOUBLE NULL,
  `YT_comments` DOUBLE NULL,
  `YT_likes` DOUBLE NULL,
  `YT_shares` DOUBLE NULL,
  `views` DOUBLE NULL,
  `comments` DOUBLE NULL,
  `likes` DOUBLE NULL,
  `shares` DOUBLE NULL,
  `posts` BIGINT NULL,
  `IG_posts` DOUBLE NULL,
  `TT_posts` DOUBLE NULL,
  `YT_posts` DOUBLE NULL,
   PRIMARY KEY (`my_row_id`)
)
ENGINE = InnoDB;
CREATE TABLE `post_tags` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `video_id` INT NULL,
  `keyword` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `posts` ( 
  `id` VARCHAR(255) NOT NULL,
  `account_id` INT NULL,
  `song_id` INT NULL,
  `artist_id` INT NULL,
  `edit_id` INT NULL,
  `title` VARCHAR(255) NULL,
  `publish_datetime` DATETIME NULL,
  `real_datetime` DATETIME NULL,
  `tiktok_video_id` VARCHAR(25) NULL,
  `youtube_video_id` VARCHAR(25) NULL,
  `instagram_video_id` VARCHAR(25) NULL,
  `instagram_web_id` VARCHAR(25) NULL,
  `account_schedule_id` INT NULL,
  `account_rental_id` INT NULL,
  `account_schedule_new_id` INT NULL,
  `platform` VARCHAR(20) NULL,
  `status` VARCHAR(20) NULL,
  `updated_at` DATETIME NULL,
  `manual_post_link` VARCHAR(250) NULL,
  `video_id` VARCHAR(250) NULL,
  `posted_date` DATE NULL,
  `is_user_first_qualified_post` TINYINT NULL,
  `value_in_cents` INT NOT NULL DEFAULT -1 ,
  `is_qualified` TINYINT NULL DEFAULT 0 ,
  `earning_rule_id` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_posts_id` UNIQUE (`id`),
  CONSTRAINT `UQ_posts_account_schedule_id_account_rental_id` UNIQUE (`account_schedule_id`, `account_rental_id`)
)
ENGINE = InnoDB;
CREATE TABLE `processors` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(255) NULL,
  `cloud_ip` VARCHAR(255) NULL DEFAULT 0 ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `prompt_formats` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(25) NULL,
  `link` VARCHAR(1000) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `shot_motions` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `shot_id` INT NOT NULL,
  `video_url` INT NULL,
  `prompt` VARCHAR(255) NULL,
  `type` VARCHAR(25) NULL,
  `model` VARCHAR(25) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `shots` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `story_id` INT NULL,
  `influencer_id` INT NULL,
  `sequence_no` INT NULL,
  `image_url` VARCHAR(1000) NULL,
  `prompt` VARCHAR(1000) NULL,
  `model` VARCHAR(25) NULL,
  `type` VARCHAR(25) NULL,
  `location` VARCHAR(25) NULL,
  `time_of_year` VARCHAR(25) NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_shots_story_id_sequence_no` UNIQUE (`story_id`, `sequence_no`)
)
ENGINE = InnoDB;
CREATE TABLE `songs` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(255) NOT NULL,
  `artist_id` INT NULL,
  `tiktok_sound_link` VARCHAR(511) NULL,
  `genre` VARCHAR(100) NULL,
  `key_signature` VARCHAR(25) NULL,
  `sentiment_score` FLOAT NULL,
  `bpm` FLOAT NULL,
  `brightness` FLOAT NULL,
  `is_manual` TINYINT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_songs_name` UNIQUE (`name`, `artist_id`)
)
ENGINE = InnoDB;
CREATE TABLE `stories` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `influencer_id` INT NULL,
  `title` VARCHAR(1000) NULL,
  `setting` VARCHAR(1000) NULL,
  `clothing` VARCHAR(1000) NULL,
  `created_at` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
  `is_initial` INT NULL DEFAULT 0 ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `tags` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `tag` VARCHAR(50) NOT NULL,
  `updated` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
  `is_public` INT NULL DEFAULT 0 ,
  `is_buyer` INT NULL DEFAULT 1 ,
  `is_seller` INT NULL DEFAULT 0 ,
  `is_avatar` INT NULL DEFAULT 0 ,
  `is_audio_only` INT NULL DEFAULT 0 ,
  `is_video_only` INT NULL DEFAULT 0 ,
  `is_audio_and_video` INT NULL DEFAULT 0 ,
  `is_deleted` INT NULL DEFAULT 0 ,
  `inspiration_id` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_tags_inspiration_id` UNIQUE (`inspiration_id`)
)
ENGINE = InnoDB;
CREATE TABLE `task_tracking` ( 
  `task_id` VARCHAR(36) NOT NULL,
  `account_id` INT NOT NULL,
  `rental_id` INT NOT NULL,
  `schedule_id` INT NOT NULL,
  `processor_id` INT NOT NULL,
  `status` ENUM('processing','completed','failed') NOT NULL,
  `result_data` TEXT NULL,
  `processed` TINYINT NULL DEFAULT 0 ,
  `created_at` DATETIME NOT NULL,
  `updated_at` DATETIME NULL,
   PRIMARY KEY (`task_id`)
)
ENGINE = InnoDB;
CREATE TABLE `temp_account_rentals_snapshot` ( 
  `my_row_id` BIGINT UNSIGNED AUTO_INCREMENT NOT NULL,
  `id` INT NOT NULL DEFAULT 0 ,
  `account_id` INT NULL,
  `buyer_id` INT NULL,
  `scheduled_date` DATE NULL,
  `listing_id` INT NULL,
  `tag_id` INT NULL,
  `campaign_id` INT NULL,
   PRIMARY KEY (`my_row_id`)
)
ENGINE = InnoDB;
CREATE TABLE `text_style` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `fill_color` VARCHAR(6) NOT NULL DEFAULT 0 ,
  `stroke_color` VARCHAR(6) NULL DEFAULT 0 ,
  `stroke_width` INT NULL DEFAULT 2 ,
  `font_size` INT NULL DEFAULT 50 ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `tiktok_accounts` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `tiktok_user_id` VARCHAR(255) NOT NULL,
  `tiktok_username` VARCHAR(100) NOT NULL,
  `tiktok_display_name` VARCHAR(255) NULL,
  `avatar_url` VARCHAR(500) NULL,
  `account_url` VARCHAR(500) NULL,
  `followers_count` INT NULL,
  `access_token` TEXT NOT NULL,
  `refresh_token` TEXT NOT NULL,
  `token_scope` VARCHAR(255) NULL,
  `access_token_expires_at` DATETIME NOT NULL,
  `refresh_token_expires_at` DATETIME NOT NULL,
  `is_active` TINYINT NOT NULL DEFAULT 1 ,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_tiktok_accounts_tiktok_user_id` UNIQUE (`tiktok_user_id`)
)
ENGINE = InnoDB;
CREATE TABLE `tiktok_artist_accounts_daily_followers` ( 
  `my_row_id` BIGINT UNSIGNED AUTO_INCREMENT NOT NULL,
  `day` DATETIME NULL,
  `artist_id` DOUBLE NULL,
  `followers` DOUBLE NULL,
   PRIMARY KEY (`my_row_id`)
)
ENGINE = InnoDB;
CREATE TABLE `tiktok_artists_daily_statistics` ( 
  `my_row_id` BIGINT UNSIGNED AUTO_INCREMENT NOT NULL,
  `artist_id` DOUBLE NULL,
  `day` DATETIME NULL,
  `views` DOUBLE NULL,
  `comments` DOUBLE NULL,
  `likes` DOUBLE NULL,
  `shares` DOUBLE NULL,
  `posts` DOUBLE NULL,
   PRIMARY KEY (`my_row_id`)
)
ENGINE = InnoDB;
CREATE TABLE `tiktok_daily_followers` ( 
  `my_row_id` BIGINT UNSIGNED AUTO_INCREMENT NOT NULL,
  `id` INT NOT NULL DEFAULT 0 ,
  `stat_group` INT NULL,
  `account_id` INT NULL,
  `follower_ct` INT NULL,
  `get_datetime` DATETIME NULL,
  `stat_date` DATE NULL,
  `day` DATE NULL,
   PRIMARY KEY (`my_row_id`)
)
ENGINE = InnoDB;
CREATE TABLE `tiktok_daily_views3` ( 
  `my_row_id` BIGINT UNSIGNED AUTO_INCREMENT NOT NULL,
  `max_comments` INT NULL,
  `max_likes` INT NULL,
  `max_shares` INT NULL,
  `max_video_views` INT NULL,
  `max_fyp_pct` FLOAT NULL,
  `artist_id` INT NULL,
  `username` VARCHAR(255) NULL,
  `stat_date` DATE NULL,
  `edit_id` INT NULL,
  `video_id` VARCHAR(255) NULL,
  `created_datetime` DATETIME NULL,
   PRIMARY KEY (`my_row_id`),
  CONSTRAINT `stat_date` UNIQUE (`stat_date`, `video_id`)
)
ENGINE = InnoDB;
CREATE TABLE `tiktok_statistics` ( 
  `my_row_id` BIGINT UNSIGNED AUTO_INCREMENT NOT NULL,
  `video_id` VARCHAR(25) NULL,
  `us_percentage` FLOAT NULL,
  `avg_time_watched` FLOAT NULL,
  `comments_ct` INT NULL,
  `likes_ct` INT NULL,
  `shares_ct` INT NULL,
  `reach` INT NULL,
  `total_time_watched` FLOAT NULL,
  `video_views` INT NULL,
  `video_duration` FLOAT NULL,
  `full_video_watched_rate` FLOAT NULL,
  `fyp_pct` FLOAT NULL,
  `sound_pct` FLOAT NULL,
  `follow_pct` FLOAT NULL,
  `get_datetime` DATETIME NULL,
  `account_id` INT NULL,
  `created_datetime` DATETIME NULL,
  `stat_group` INT NULL,
  `stat_date` DATE NULL,
   PRIMARY KEY (`my_row_id`),
  CONSTRAINT `UQ_tiktok_statistics_video_id_stat_group` UNIQUE (`video_id`, `stat_group`)
)
ENGINE = InnoDB;
CREATE TABLE `tiktok_statistics_summary` ( 
  `my_row_id` BIGINT UNSIGNED AUTO_INCREMENT NOT NULL,
  `video_id` VARCHAR(25) NULL,
  `day` DATE NULL,
  `max_video_views` INT NULL,
  `avg_time_watched` DOUBLE NULL,
  `avg_video_duration` DOUBLE NULL,
  `avg_full_video_watched_rate` DOUBLE NULL,
  `avg_fyp_pct` DOUBLE NULL,
  `max_likes_ct` INT NULL,
  `max_comments_ct` INT NULL,
  `artist_id` INT NULL,
  `username` VARCHAR(50) NULL,
   PRIMARY KEY (`my_row_id`)
)
ENGINE = InnoDB;
CREATE TABLE `tiktok_videos` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `tiktok_id` VARCHAR(255) NULL,
  `author` VARCHAR(255) NULL,
  `description` TEXT NULL,
  `url` TEXT NULL,
  `video_file` VARCHAR(255) NULL,
  `audio_file` VARCHAR(255) NULL,
  `clap_analysis` JSON NULL,
  `scene_count` INT NULL,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`),
  CONSTRAINT `tiktok_id` UNIQUE (`tiktok_id`)
)
ENGINE = InnoDB;
CREATE TABLE `tiktoks` ( 
  `id` VARCHAR(25) NOT NULL,
  `account_id` INT NULL,
  `edit_id` INT NULL,
  `title` VARCHAR(255) NULL,
  `publish_datetime` DATETIME NULL,
  `real_datetime` DATETIME NULL,
  `video_id` VARCHAR(25) NULL,
  `youtube_video_id` VARCHAR(25) NULL,
  `instagram_video_id` VARCHAR(25) NULL,
  `instagram_web_id` VARCHAR(25) NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_tiktoks_edit_id` UNIQUE (`edit_id`)
)
ENGINE = InnoDB;
CREATE TABLE `transaction_details` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `transaction_id` INT NULL,
  `account_rental_id` INT NULL,
  `account_schedule_id` INT NULL,
  `tokens` INT NULL,
  `account_schedule_new_id` INT NULL,
  `status` VARCHAR(20) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `transactions` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `buyer_id` INT NULL,
  `seller_id` INT NULL,
  `listing_id` INT NULL,
  `status` VARCHAR(10) NULL,
  `tokens` INT NULL,
  `timestamp` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
  `type` VARCHAR(16) NULL,
  `campaign_id` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `user_account_edit_profiles` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `user_id` INT NOT NULL,
  `aep_id` INT NOT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_user_account_edit_profiles_user_id_aep_id` UNIQUE (`user_id`, `aep_id`)
)
ENGINE = InnoDB;
CREATE TABLE `user_accounts` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `user_id` INT NULL,
  `account_id` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_user_accounts_user_id_account_id` UNIQUE (`user_id`, `account_id`)
)
ENGINE = InnoDB;
CREATE TABLE `user_artists` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `user_id` INT NULL,
  `artist_id` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_user_artists_user_id_artist_id` UNIQUE (`user_id`, `artist_id`)
)
ENGINE = InnoDB;
CREATE TABLE `user_earnings` ( 
  `id` VARCHAR(255) NOT NULL,
  `user_id` INT NOT NULL,
  `calculation_date` DATE NOT NULL,
  `qualifying_post_count` INT NULL DEFAULT 0 ,
  `first_post_earnings` DECIMAL(10,2) NULL DEFAULT 0.00 ,
  `additional_posts_earnings` DECIMAL(10,2) NULL DEFAULT 0.00 ,
  `referral_earnings` DECIMAL(10,2) NULL DEFAULT 0.00 ,
  `total_earnings` DECIMAL(10,2) NULL DEFAULT 0.00 ,
  `last_updated` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `user_post_profile_groups` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `user_id` INT NULL,
  `post_profile_group_id` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_user_post_profile_groups_user_id_post_profile_group_id` UNIQUE (`user_id`, `post_profile_group_id`)
)
ENGINE = InnoDB;
CREATE TABLE `user_posts` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `user_id` INT NULL,
  `post_id` VARCHAR(255) NULL,
  `account_id` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `user_purchases` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `user_id` INT NULL,
  `tokens` INT NULL,
  `timestamp` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
  `is_credited` INT NULL DEFAULT 0 ,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `user_tags` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `user_id` INT NULL,
  `tag_id` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_user_tags_user_id_tag_id` UNIQUE (`user_id`, `tag_id`)
)
ENGINE = InnoDB;
CREATE TABLE `user_timeslots` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(10) NULL,
  `timeslot` VARCHAR(8) NULL,
  `user_id` INT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_user_publish_times_name_user_id` UNIQUE (`name`, `user_id`)
)
ENGINE = InnoDB;
CREATE TABLE `users` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `email` VARCHAR(255) NOT NULL,
  `password` VARCHAR(255) NULL,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
  `updated_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
  `is_admin` INT NULL DEFAULT 0 ,
  `code` VARCHAR(15) NULL,
  `tos` INT NOT NULL DEFAULT 0 ,
  `privacy_policy` INT NOT NULL DEFAULT 0 ,
  `marketing` INT NOT NULL DEFAULT 0 ,
  `name` VARCHAR(255) NULL,
  `personal_referral_code` VARCHAR(15) NULL,
  `is_creator` INT NULL DEFAULT 0 ,
  `ip_addess` VARCHAR(255) NULL,
  `auto_refill_enabled` INT NULL DEFAULT 0 ,
  `stripe_customer_id` VARCHAR(255) NULL,
  `daily_refill_amount` DECIMAL(10,2) NULL DEFAULT 25.00 ,
  `minimum_balance` INT NULL DEFAULT 15 ,
  `referred_by` INT NULL,
  `referral_date` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
  `is_verified` INT NOT NULL DEFAULT 0 ,
  `first_time_user` INT NOT NULL DEFAULT 1 ,
  `manual_posts` INT NULL DEFAULT 0 ,
  `firebase_uid` VARCHAR(255) NULL,
  `is_restricted` TINYINT NOT NULL DEFAULT 0 ,
  `first_post_backfilled` TINYINT NOT NULL DEFAULT 0 ,
  `first_qualified_post_id` VARCHAR(250) NULL,
  `signup_ip_address` VARCHAR(100) NULL,
  `signup_country` VARCHAR(100) NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `email` UNIQUE (`email`),
  CONSTRAINT `UQ_users_email` UNIQUE (`email`),
  CONSTRAINT `uq_personal_referral_code` UNIQUE (`personal_referral_code`)
)
ENGINE = InnoDB;
CREATE TABLE `vfx_group_vfxs` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `vfx_group_id` INT NULL,
  `vfx_id` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `vfx_groups` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `vfx_group_name` VARCHAR(100) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `vfxs` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `vfx_name` VARCHAR(100) NULL,
  `marker_time` FLOAT NULL,
  `duration` FLOAT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_vfxs_vfx_name` UNIQUE (`vfx_name`)
)
ENGINE = InnoDB;
CREATE TABLE `video_main_characters` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `video_id` INT NULL,
  `character` VARCHAR(50) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `video_segments` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `text` VARCHAR(255) NULL,
  `start_time` FLOAT NULL,
  `end_time` FLOAT NULL,
  `video_id` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `video_tags` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `tag_id` INT NOT NULL,
  `video_id` INT NOT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_video_tags_tag_id_video_id` UNIQUE (`tag_id`, `video_id`)
)
ENGINE = InnoDB;
CREATE TABLE `video_text` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `text` VARCHAR(10000) NULL,
  `is_openai` INT NULL DEFAULT 0 ,
  `is_active` INT NULL DEFAULT 1 ,
  `is_gemini` INT NULL DEFAULT 0 ,
  `campaign_id` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `video_text_tags` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `video_text_id` INT NULL,
  `tag_id` INT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `video_transcripts` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `video_id` INT NOT NULL,
  `transcript` VARCHAR(5000) NOT NULL,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_video_transcript_video_id` UNIQUE (`video_id`)
)
ENGINE = InnoDB;
CREATE TABLE `video_word_segments` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `video_id` INT NOT NULL,
  `word` VARCHAR(255) NULL,
  `start_time` FLOAT NULL,
  `end_time` FLOAT NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `videos` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `name` VARCHAR(255) NOT NULL,
  `duration` FLOAT NULL,
  `width` INT NULL,
  `height` INT NULL,
  `is_active` INT NULL DEFAULT 1 ,
  `song_id` INT NULL,
  `artist_id` INT NULL,
  `is_interview` INT NULL DEFAULT 0 ,
  `is_lyric_overlay` INT NULL DEFAULT 0 ,
  `uploaded` DATETIME NULL DEFAULT CURRENT_TIMESTAMP ,
  `ext` VARCHAR(4) NULL,
  `is_video_and_audio` INT NULL DEFAULT 1 ,
  `is_audio_only` INT NULL DEFAULT 0 ,
   PRIMARY KEY (`id`),
  CONSTRAINT `UQ_music_videos_name` UNIQUE (`name`)
)
ENGINE = InnoDB;
CREATE TABLE `withdraws` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `user_id` INT NOT NULL,
  `amount` DECIMAL(10,2) NOT NULL,
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
  `updated_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ,
  `crypto_type` VARCHAR(10) NULL,
  `wallet_address` VARCHAR(100) NULL,
  `transaction_hash` VARCHAR(100) NULL,
  `status` VARCHAR(20) NULL DEFAULT 'pending' ,
  `withdrawal_method` VARCHAR(20) NULL DEFAULT 'crypto' ,
  `withdrawal_id` VARCHAR(50) NULL,
  `error_message` VARCHAR(250) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `youtube_secrets` ( 
  `id` INT AUTO_INCREMENT NOT NULL,
  `client_id` VARCHAR(255) NULL,
  `client_secret` VARCHAR(255) NULL,
  `email_address` VARCHAR(255) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
CREATE TABLE `yt_categories` ( 
  `id` INT NOT NULL,
  `category_name` VARCHAR(255) NULL,
   PRIMARY KEY (`id`)
)
ENGINE = InnoDB;
ALTER TABLE `account_edit_profile_comp_layers` ADD CONSTRAINT `FK_account_edit_profile_comp_layers_edit_profile_id` FOREIGN KEY (`edit_profile_id`) REFERENCES `account_edit_profiles` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_edit_profile_comp_layers` ADD CONSTRAINT `FK_account_edit_profile_comp_layers_layer_id` FOREIGN KEY (`layer_id`) REFERENCES `main_comp_layers` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_edit_profile_comp_layers` ADD CONSTRAINT `FK_account_edit_profile_comp_layers_tag_id` FOREIGN KEY (`tag_id`) REFERENCES `tags` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_edit_profile_comp_layers` ADD CONSTRAINT `FK_account_edit_profile_comp_layers_vfx_group_id` FOREIGN KEY (`vfx_group_id`) REFERENCES `vfx_groups` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `account_edit_profile_comp_layers` ADD CONSTRAINT `FK_account_edit_profile_comp_layers_visualizer_first_tag_id` FOREIGN KEY (`visualizer_first_tag_id`) REFERENCES `tags` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_edit_profiles` ADD CONSTRAINT `FK_account_edit_profiles_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_edit_profiles` ADD CONSTRAINT `FK_account_edit_profiles_artist_id` FOREIGN KEY (`artist_id`) REFERENCES `artists` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_edit_profiles` ADD CONSTRAINT `FK_account_edit_profiles_main_comp_id` FOREIGN KEY (`main_comp_id`) REFERENCES `main_comps` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `account_edit_profiles` ADD CONSTRAINT `FK_account_edit_profiles_processor_id` FOREIGN KEY (`processor_id`) REFERENCES `processors` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_edit_queue` ADD CONSTRAINT `FK_account_post_queue_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_edit_queue` ADD CONSTRAINT `FK_account_post_queue_edit_id` FOREIGN KEY (`edit_id`) REFERENCES `edits` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_edit_queue` ADD CONSTRAINT `FK_account_post_queue_rental_id` FOREIGN KEY (`rental_id`) REFERENCES `account_rentals` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_edit_queue` ADD CONSTRAINT `FK_account_post_queue_schedule_id` FOREIGN KEY (`schedule_id`) REFERENCES `account_schedules_new` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_niches` ADD CONSTRAINT `FK_account_niches_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_niches` ADD CONSTRAINT `FK_account_niches_niche_id` FOREIGN KEY (`niche_id`) REFERENCES `niches` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_post_profile_groups` ADD CONSTRAINT `FK_account_post_profile_groups_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_post_profile_groups` ADD CONSTRAINT `FK_account_post_profile_groups_group_id` FOREIGN KEY (`group_id`) REFERENCES `post_profile_groups` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_rentals` ADD CONSTRAINT `FK_account_rentals_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_rentals` ADD CONSTRAINT `FK_account_rentals_buyer_id` FOREIGN KEY (`buyer_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_rentals` ADD CONSTRAINT `FK_account_rentals_campaign_id` FOREIGN KEY (`campaign_id`) REFERENCES `campaigns` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `account_rentals` ADD CONSTRAINT `FK_account_rentals_tag_id` FOREIGN KEY (`tag_id`) REFERENCES `tags` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_rentals` ADD CONSTRAINT `FK_rentals_listing_id` FOREIGN KEY (`listing_id`) REFERENCES `listings` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_schedules` ADD CONSTRAINT `FK_rental_post_schedules_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_schedules` ADD CONSTRAINT `FK_rental_post_schedules_post_profile_group_id` FOREIGN KEY (`post_profile_group_id`) REFERENCES `post_profile_groups` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_schedules` ADD CONSTRAINT `FK_rental_post_schedules_publish_time_id` FOREIGN KEY (`timeslot_id`) REFERENCES `user_timeslots` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `account_schedules_new` ADD CONSTRAINT `FK_account_schedules_new_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `accounts` ADD CONSTRAINT `FK_accounts_artist_id` FOREIGN KEY (`artist_id`) REFERENCES `artists` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT;
ALTER TABLE `accounts` ADD CONSTRAINT `FK_accounts_avatar_id` FOREIGN KEY (`avatar_id`) REFERENCES `avatars` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `accounts` ADD CONSTRAINT `FK_accounts_influencer_id` FOREIGN KEY (`influencer_id`) REFERENCES `influencers` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `accounts` ADD CONSTRAINT `FK_accounts_niche_id` FOREIGN KEY (`niche_id`) REFERENCES `niches` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `accounts` ADD CONSTRAINT `FK_accounts_overlay_id` FOREIGN KEY (`overlay_id`) REFERENCES `overlays` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `accounts` ADD CONSTRAINT `FK_accounts_post_profile_group_id` FOREIGN KEY (`post_profile_group_id`) REFERENCES `post_profile_groups` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `campaign_captions` ADD CONSTRAINT `FK_campaign_captions_campaign_id` FOREIGN KEY (`campaign_id`) REFERENCES `campaigns` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `campaign_ideas` ADD CONSTRAINT `FK_campaign_ideas_campaign_id` FOREIGN KEY (`campaign_id`) REFERENCES `campaigns` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `campaign_references` ADD CONSTRAINT `refs` FOREIGN KEY (`campaign_id`) REFERENCES `campaigns` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `campaigns` ADD CONSTRAINT `FK_campaigns_artist_id` FOREIGN KEY (`artist_id`) REFERENCES `artists` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `campaigns` ADD CONSTRAINT `FK_campaigns_niche_id` FOREIGN KEY (`niche_id`) REFERENCES `niches` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `campaigns` ADD CONSTRAINT `FK_campaigns_song_id` FOREIGN KEY (`song_id`) REFERENCES `songs` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `campaigns` ADD CONSTRAINT `FK_campaigns_tag_id` FOREIGN KEY (`tag_id`) REFERENCES `tags` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `campaigns` ADD CONSTRAINT `FK_campaigns_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `captions` ADD CONSTRAINT `FK_captions_campaign_id` FOREIGN KEY (`campaign_id`) REFERENCES `campaigns` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `clipping_queue` ADD CONSTRAINT `FK_clipping_queue_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `distribution_logs` ADD CONSTRAINT `FK_distribution_logs_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `distribution_logs` ADD CONSTRAINT `FK_distribution_logs_account_rental_id` FOREIGN KEY (`account_rental_id`) REFERENCES `account_rentals` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `distribution_logs` ADD CONSTRAINT `FK_distribution_logs_account_schedule_id` FOREIGN KEY (`account_schedule_id`) REFERENCES `account_schedules` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `distribution_logs` ADD CONSTRAINT `FK_distribution_logs_post_profile_group_id` FOREIGN KEY (`post_profile_group_id`) REFERENCES `post_profile_groups` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `distribution_logs` ADD CONSTRAINT `FK_distribution_logs_processor_id` FOREIGN KEY (`processor_id`) REFERENCES `processors` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `distribution_logs` ADD CONSTRAINT `FK_distribution_logs_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `earning_rules_details` ADD CONSTRAINT `fk_rule_id` FOREIGN KEY (`rule_id`) REFERENCES `earning_rules` (`id`) ON DELETE RESTRICT ON UPDATE NO ACTION;
ALTER TABLE `edit_profile_template_comp_layers` ADD CONSTRAINT `FK_edit_profile_template_comp_layers_edit_profile_id` FOREIGN KEY (`edit_profile_id`) REFERENCES `edit_profile_templates` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `edit_profile_template_comp_layers` ADD CONSTRAINT `FK_edit_profile_template_comp_layers_layer_id` FOREIGN KEY (`layer_id`) REFERENCES `main_comp_layers` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `edit_profile_template_comp_layers` ADD CONSTRAINT `FK_edit_profile_template_comp_layers_tag_id` FOREIGN KEY (`tag_id`) REFERENCES `tags` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `edit_profile_template_comp_layers` ADD CONSTRAINT `FK_edit_profile_template_comp_layers_text_first_tag_id` FOREIGN KEY (`text_first_tag_id`) REFERENCES `tags` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `edit_profile_template_comp_layers` ADD CONSTRAINT `FK_edit_profile_template_comp_layers_vfx_group_id` FOREIGN KEY (`vfx_group_id`) REFERENCES `vfx_groups` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `edit_profile_template_comp_layers` ADD CONSTRAINT `FK_edit_profile_template_comp_layers_visualizer_first_tag_id` FOREIGN KEY (`visualizer_first_tag_id`) REFERENCES `tags` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `edit_profile_templates` ADD CONSTRAINT `FK_edit_profile_templates_main_comp_id` FOREIGN KEY (`main_comp_id`) REFERENCES `main_comps` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `edit_statuses` ADD CONSTRAINT `FK_edit_statuses_account_edit_profile_id` FOREIGN KEY (`account_edit_profile_id`) REFERENCES `account_edit_profiles` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `edit_statuses` ADD CONSTRAINT `FK_edit_statuses_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `edit_statuses` ADD CONSTRAINT `FK_edit_statuses_edit_id` FOREIGN KEY (`edit_id`) REFERENCES `edits` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `edit_statuses` ADD CONSTRAINT `FK_edit_statuses_processor_id` FOREIGN KEY (`processor_id`) REFERENCES `processors` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `edits` ADD CONSTRAINT `FK_edits_story_id` FOREIGN KEY (`story_id`) REFERENCES `stories` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `gen_tags` ADD CONSTRAINT `FK_gen_tags_ref_id` FOREIGN KEY (`object_id`) REFERENCES `gen_objects` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `gen_tags` ADD CONSTRAINT `FK_gen_tags_style_id` FOREIGN KEY (`style_id`) REFERENCES `gen_styles` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `gen_tags` ADD CONSTRAINT `FK_gen_tags_tag_id` FOREIGN KEY (`tag_id`) REFERENCES `tags` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `hooks` ADD CONSTRAINT `FK_hooks_campaign_id` FOREIGN KEY (`campaign_id`) REFERENCES `campaigns` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `listing_images` ADD CONSTRAINT `FK_listing_images_listing_id` FOREIGN KEY (`listing_id`) REFERENCES `listings` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `listing_images_history` ADD CONSTRAINT `listing_images_history_ibfk_1` FOREIGN KEY (`listing_id`) REFERENCES `listings` (`id`) ON DELETE NO ACTION ON UPDATE NO ACTION;
ALTER TABLE `listing_images_history` ADD CONSTRAINT `listing_images_history_ibfk_2` FOREIGN KEY (`changed_by`) REFERENCES `users` (`id`) ON DELETE NO ACTION ON UPDATE NO ACTION;
ALTER TABLE `listings` ADD CONSTRAINT `FK_listings_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `listings` ADD CONSTRAINT `FK_listings_post_profile_group_id` FOREIGN KEY (`post_profile_group_id`) REFERENCES `post_profile_groups` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `listings` ADD CONSTRAINT `FK_user_listings_user_id` FOREIGN KEY (`seller_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `listings_history` ADD CONSTRAINT `FK_listings_history_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `listings_history` ADD CONSTRAINT `FK_listings_history_listing_id` FOREIGN KEY (`listing_id`) REFERENCES `listings` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `main_comp_layers` ADD CONSTRAINT `FK_main_comp_layers_main_comp_id` FOREIGN KEY (`main_comp_id`) REFERENCES `main_comps` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `manual_orders` ADD CONSTRAINT `FK_manual_orders_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `manual_orders` ADD CONSTRAINT `FK_manual_orders_campaign_id` FOREIGN KEY (`campaign_id`) REFERENCES `campaigns` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `manual_orders` ADD CONSTRAINT `FK_manual_orders_edit_id` FOREIGN KEY (`edit_id`) REFERENCES `edits` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `manual_orders` ADD CONSTRAINT `FK_manual_orders_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `niche_templates` ADD CONSTRAINT `FK_niche_templates_niche_id` FOREIGN KEY (`niche_id`) REFERENCES `niches` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `niche_templates` ADD CONSTRAINT `FK_niche_templates_template_id` FOREIGN KEY (`template_id`) REFERENCES `edit_profile_templates` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `niches` ADD CONSTRAINT `FK_niches_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `order_accounts` ADD CONSTRAINT `FK_order_accounts_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `order_tiktok_diversification_labels` ADD CONSTRAINT `FK_order_tiktok_diversification_labels_order_tiktok_id` FOREIGN KEY (`order_tiktok_id`) REFERENCES `order_tiktoks` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `order_tiktok_information` ADD CONSTRAINT `FK_order_information_order_id` FOREIGN KEY (`order_tiktok_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `order_tiktok_statistics` ADD CONSTRAINT `FK_order_tiktok_statistics_order_tiktok_id` FOREIGN KEY (`order_tiktok_id`) REFERENCES `order_tiktoks` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `order_tiktok_suggested_tags` ADD CONSTRAINT `FK_order_tiktok_suggested_tags_order_tiktok_id` FOREIGN KEY (`order_tiktok_id`) REFERENCES `order_tiktoks` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `order_tiktoks` ADD CONSTRAINT `FK_order_tiktoks_record_id` FOREIGN KEY (`record_id`) REFERENCES `orders` (`record_id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `orders` ADD CONSTRAINT `FK_orders_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `orders` ADD CONSTRAINT `FK_orders_edit_id` FOREIGN KEY (`edit_id`) REFERENCES `edits` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `overlay_tags` ADD CONSTRAINT `FK_overlay_tags_overlay_id` FOREIGN KEY (`overlay_id`) REFERENCES `overlays` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `overlay_tags` ADD CONSTRAINT `FK_overlay_tags_tag_id` FOREIGN KEY (`tag_id`) REFERENCES `tags` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `overlay_text` ADD CONSTRAINT `FK_overlay_text_overlay_id` FOREIGN KEY (`overlay_id`) REFERENCES `overlays` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `overlays` ADD CONSTRAINT `FK_overlays_avatar_id` FOREIGN KEY (`avatar_id`) REFERENCES `avatars` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `overlays` ADD CONSTRAINT `FK_overlays_inspiration_id` FOREIGN KEY (`inspiration_id`) REFERENCES `inspirations` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `overlays` ADD CONSTRAINT `FK_overlays_similar_artist_id` FOREIGN KEY (`similar_artist_id`) REFERENCES `artist_similar` (`id`) ON DELETE NO ACTION ON UPDATE NO ACTION;
ALTER TABLE `post_profile_group_captions` ADD CONSTRAINT `FK_post_profile_group_captions_post_profile_group_id` FOREIGN KEY (`post_profile_group_id`) REFERENCES `post_profile_groups` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `post_profile_group_edit_profiles` ADD CONSTRAINT `FK_post_profile_group_edit_profiles_aep_id` FOREIGN KEY (`aep_id`) REFERENCES `account_edit_profiles` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `post_profile_group_edit_profiles` ADD CONSTRAINT `FK_post_profile_group_edit_profiles_group_id` FOREIGN KEY (`group_id`) REFERENCES `post_profile_groups` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `post_profile_groups` ADD CONSTRAINT `FK_post_profile_groups_processor_id` FOREIGN KEY (`processor_id`) REFERENCES `processors` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `post_statistics` ADD CONSTRAINT `FK_post_statistics_post_id` FOREIGN KEY (`post_id`) REFERENCES `posts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `posts` ADD CONSTRAINT `FK_posts_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `posts` ADD CONSTRAINT `FK_posts_account_rental_id` FOREIGN KEY (`account_rental_id`) REFERENCES `account_rentals` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `posts` ADD CONSTRAINT `FK_posts_account_schedule_id` FOREIGN KEY (`account_schedule_id`) REFERENCES `account_schedules` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `posts` ADD CONSTRAINT `FK_posts_account_schedule_new_id` FOREIGN KEY (`account_schedule_new_id`) REFERENCES `account_schedules_new` (`id`) ON DELETE SET NULL ON UPDATE CASCADE;
ALTER TABLE `posts` ADD CONSTRAINT `FK_posts_earning_rule_id` FOREIGN KEY (`earning_rule_id`) REFERENCES `earning_rules_details` (`id`) ON DELETE NO ACTION ON UPDATE CASCADE;
ALTER TABLE `posts` ADD CONSTRAINT `FK_posts_edit_id` FOREIGN KEY (`edit_id`) REFERENCES `edits` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `shots` ADD CONSTRAINT `FK_shots_influencer_id` FOREIGN KEY (`influencer_id`) REFERENCES `influencers` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `shots` ADD CONSTRAINT `FK_shots_story_id` FOREIGN KEY (`story_id`) REFERENCES `stories` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `songs` ADD CONSTRAINT `FK_songs_artist_id` FOREIGN KEY (`artist_id`) REFERENCES `artists` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `stories` ADD CONSTRAINT `FK_stories_influencer_id` FOREIGN KEY (`influencer_id`) REFERENCES `influencers` (`id`) ON DELETE CASCADE ON UPDATE NO ACTION;
ALTER TABLE `tags` ADD CONSTRAINT `FK_tags_inspiration_id` FOREIGN KEY (`inspiration_id`) REFERENCES `inspirations` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `tiktoks` ADD CONSTRAINT `FK_tiktoks_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;
ALTER TABLE `transaction_details` ADD CONSTRAINT `FK_transaction_details_account_rental_id` FOREIGN KEY (`account_rental_id`) REFERENCES `account_rentals` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `transaction_details` ADD CONSTRAINT `FK_transaction_details_account_schedule_id` FOREIGN KEY (`account_schedule_id`) REFERENCES `account_schedules` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `transaction_details` ADD CONSTRAINT `FK_transaction_details_account_schedule_new_id` FOREIGN KEY (`account_schedule_new_id`) REFERENCES `account_schedules_new` (`id`) ON DELETE SET NULL ON UPDATE CASCADE;
ALTER TABLE `transaction_details` ADD CONSTRAINT `FK_transaction_details_transaction_id` FOREIGN KEY (`transaction_id`) REFERENCES `transactions` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `transactions` ADD CONSTRAINT `FK_transactions_buyer_id` FOREIGN KEY (`buyer_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `transactions` ADD CONSTRAINT `FK_transactions_listing_id` FOREIGN KEY (`listing_id`) REFERENCES `listings` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `transactions` ADD CONSTRAINT `FK_transactions_seller_id` FOREIGN KEY (`seller_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_account_edit_profiles` ADD CONSTRAINT `FK_user_account_edit_profiles_aep_id` FOREIGN KEY (`aep_id`) REFERENCES `account_edit_profiles` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_account_edit_profiles` ADD CONSTRAINT `FK_user_account_edit_profiles_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_accounts` ADD CONSTRAINT `FK_user_accounts_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_accounts` ADD CONSTRAINT `FK_user_accounts_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_artists` ADD CONSTRAINT `FK_user_artists_artist_id` FOREIGN KEY (`artist_id`) REFERENCES `artists` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_artists` ADD CONSTRAINT `FK_user_artists_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_post_profile_groups` ADD CONSTRAINT `FK_user_post_profile_groups_post_profile_group_id` FOREIGN KEY (`post_profile_group_id`) REFERENCES `post_profile_groups` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_post_profile_groups` ADD CONSTRAINT `FK_user_post_profile_groups_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_posts` ADD CONSTRAINT `FK_user_posts_account_id` FOREIGN KEY (`account_id`) REFERENCES `accounts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_posts` ADD CONSTRAINT `FK_user_posts_post_id` FOREIGN KEY (`post_id`) REFERENCES `posts` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_posts` ADD CONSTRAINT `FK_user_posts_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_purchases` ADD CONSTRAINT `FK_user_purchases_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_tags` ADD CONSTRAINT `FK_user_tags_tag_id` FOREIGN KEY (`tag_id`) REFERENCES `tags` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_tags` ADD CONSTRAINT `FK_user_tags_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `user_timeslots` ADD CONSTRAINT `FK_user_publish_times_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `users` ADD CONSTRAINT `FK_users_first_qualified_post_id` FOREIGN KEY (`first_qualified_post_id`) REFERENCES `posts` (`id`) ON DELETE SET NULL ON UPDATE CASCADE;
ALTER TABLE `users` ADD CONSTRAINT `FK_users_referred_by` FOREIGN KEY (`referred_by`) REFERENCES `users` (`id`) ON DELETE SET NULL ON UPDATE CASCADE;
ALTER TABLE `vfx_group_vfxs` ADD CONSTRAINT `FK_vfx_group_vfxs_vfx_group_id` FOREIGN KEY (`vfx_group_id`) REFERENCES `vfx_groups` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `vfx_group_vfxs` ADD CONSTRAINT `FK_vfx_group_vfxs_vfx_id` FOREIGN KEY (`vfx_id`) REFERENCES `vfxs` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `video_main_characters` ADD CONSTRAINT `FK_video_main_characters_video_id` FOREIGN KEY (`video_id`) REFERENCES `videos` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `video_segments` ADD CONSTRAINT `FK_video_segments_video_id` FOREIGN KEY (`video_id`) REFERENCES `videos` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `video_tags` ADD CONSTRAINT `FK_video_tags_tag_id` FOREIGN KEY (`tag_id`) REFERENCES `tags` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `video_tags` ADD CONSTRAINT `FK_video_tags_video_id` FOREIGN KEY (`video_id`) REFERENCES `videos` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `video_text` ADD CONSTRAINT `FK_video_text_campaign_id` FOREIGN KEY (`campaign_id`) REFERENCES `campaigns` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `video_text_tags` ADD CONSTRAINT `FK_video_text_tags_tag_id` FOREIGN KEY (`tag_id`) REFERENCES `tags` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `video_text_tags` ADD CONSTRAINT `FK_video_text_tags_video_text_id` FOREIGN KEY (`video_text_id`) REFERENCES `video_text` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `video_word_segments` ADD CONSTRAINT `FK_video_word_segments_video_id` FOREIGN KEY (`video_id`) REFERENCES `videos` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `videos` ADD CONSTRAINT `FK_videos_artist_id` FOREIGN KEY (`artist_id`) REFERENCES `artists` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `videos` ADD CONSTRAINT `FK_videos_song_id` FOREIGN KEY (`song_id`) REFERENCES `songs` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE `withdraws` ADD CONSTRAINT `fk_withdraws_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;
