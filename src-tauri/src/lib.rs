use serde::{Deserialize, Serialize};
use std::fs;
use std::path::PathBuf;
use std::sync::Mutex;
use tauri::State;

const ALLOWED_EXECUTION_MODES: [&str; 3] = ["ADAPTIVE", "LOCAL_ONLY", "PRIVATE_CORE"];

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct DeviceConfig {
    pub device_id: Option<String>,
    pub device_name: String,
    pub device_token: Option<String>,
    pub core_endpoint: String,
    pub execution_mode: String, // "ADAPTIVE", "LOCAL_ONLY", "PRIVATE_CORE"
}

impl Default for DeviceConfig {
    fn default() -> Self {
        Self {
            device_id: None,
            device_name: "Desktop Workstation".to_string(),
            device_token: None,
            core_endpoint: "http://127.0.0.1:8000".to_string(),
            execution_mode: "ADAPTIVE".to_string(),
        }
    }
}

pub struct AppState {
    pub config: Mutex<DeviceConfig>,
    pub storage_path: PathBuf,
}

impl AppState {
    pub fn new(storage_path: PathBuf) -> Self {
        let cfg = Self::load_from_path(&storage_path).unwrap_or_default();
        Self {
            config: Mutex::new(cfg),
            storage_path,
        }
    }

    pub fn default_storage_path() -> PathBuf {
        let base = std::env::var("APPDATA")
            .or_else(|_| std::env::var("HOME"))
            .map(PathBuf::from)
            .unwrap_or_else(|_| std::env::temp_dir());
        base.join(".nav-desktop").join("device_config.json")
    }

    fn load_from_path(path: &PathBuf) -> Option<DeviceConfig> {
        let raw = fs::read_to_string(path).ok()?;
        let parsed: DeviceConfig = serde_json::from_str(&raw).ok()?;
        Some(parsed)
    }

    fn persist(&self, cfg: &DeviceConfig) -> Result<(), String> {
        if let Some(parent) = self.storage_path.parent() {
            fs::create_dir_all(parent).map_err(|e| format!("Failed to create config dir: {e}"))?;
        }
        let serialized = serde_json::to_string_pretty(cfg)
            .map_err(|e| format!("Failed to serialize config: {e}"))?;
        fs::write(&self.storage_path, serialized)
            .map_err(|e| format!("Failed to write config file: {e}"))?;
        Ok(())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct NodeStatus {
    pub paired: bool,
    pub device_id: Option<String>,
    pub device_name: String,
    pub core_endpoint: String,
    pub execution_mode: String,
    pub app_version: String,
}

pub fn build_node_status(cfg: &DeviceConfig) -> NodeStatus {
    NodeStatus {
        paired: cfg.device_token.is_some() && cfg.device_id.is_some(),
        device_id: cfg.device_id.clone(),
        device_name: cfg.device_name.clone(),
        core_endpoint: cfg.core_endpoint.clone(),
        execution_mode: cfg.execution_mode.clone(),
        app_version: env!("CARGO_PKG_VERSION").to_string(),
    }
}

#[tauri::command]
fn get_node_status(state: State<AppState>) -> Result<NodeStatus, String> {
    let cfg = state.config.lock().map_err(|e| e.to_string())?;
    Ok(build_node_status(&cfg))
}

#[tauri::command]
fn set_device_credentials(
    device_id: String,
    device_token: String,
    state: State<AppState>,
) -> Result<(), String> {
    let trimmed_id = device_id.trim().to_string();
    let trimmed_token = device_token.trim().to_string();
    if trimmed_id.is_empty() || trimmed_token.is_empty() {
        return Err("device_id and device_token must not be empty.".to_string());
    }
    let mut cfg = state.config.lock().map_err(|e| e.to_string())?;
    cfg.device_id = Some(trimmed_id);
    cfg.device_token = Some(trimmed_token);
    state.persist(&cfg)
}

#[tauri::command]
fn clear_device_credentials(state: State<AppState>) -> Result<NodeStatus, String> {
    let mut cfg = state.config.lock().map_err(|e| e.to_string())?;
    cfg.device_id = None;
    cfg.device_token = None;
    state.persist(&cfg)?;
    Ok(build_node_status(&cfg))
}

#[tauri::command]
fn set_execution_mode(mode: String, state: State<AppState>) -> Result<(), String> {
    let normalized = mode.trim().to_uppercase();
    if !ALLOWED_EXECUTION_MODES.contains(&normalized.as_str()) {
        return Err(format!(
            "Unsupported execution mode '{}'. Allowed: ADAPTIVE, LOCAL_ONLY, PRIVATE_CORE.",
            mode
        ));
    }
    let mut cfg = state.config.lock().map_err(|e| e.to_string())?;
    cfg.execution_mode = normalized;
    state.persist(&cfg)
}

#[tauri::command]
fn set_core_endpoint(endpoint: String, state: State<AppState>) -> Result<NodeStatus, String> {
    let trimmed = endpoint.trim().trim_end_matches('/').to_string();
    if !trimmed.starts_with("http://") && !trimmed.starts_with("https://") {
        return Err("Core endpoint must start with http:// or https://".to_string());
    }
    let mut cfg = state.config.lock().map_err(|e| e.to_string())?;
    cfg.core_endpoint = trimmed;
    state.persist(&cfg)?;
    Ok(build_node_status(&cfg))
}

#[tauri::command]
fn get_auth_token(state: State<AppState>) -> Result<Option<String>, String> {
    let cfg = state.config.lock().map_err(|e| e.to_string())?;
    Ok(cfg.device_token.clone())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let initial_state = AppState::new(AppState::default_storage_path());

    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .manage(initial_state)
        .invoke_handler(tauri::generate_handler![
            get_node_status,
            set_device_credentials,
            clear_device_credentials,
            set_execution_mode,
            set_core_endpoint,
            get_auth_token
        ])
        .run(tauri::generate_context!())
        .expect("error while running NAV desktop application");
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    fn temp_config_path(suffix: &str) -> PathBuf {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        std::env::temp_dir()
            .join(format!("nav_desktop_test_{nanos}_{suffix}"))
            .join("device_config.json")
    }

    #[test]
    fn test_default_node_status_unpaired() {
        let path = temp_config_path("default");
        let state = AppState::new(path);
        let cfg = state.config.lock().unwrap();
        let status = build_node_status(&cfg);
        assert!(!status.paired);
        assert_eq!(status.execution_mode, "ADAPTIVE");
        assert_eq!(status.core_endpoint, "http://127.0.0.1:8000");
    }

    #[test]
    fn test_persistence_across_restart() {
        let path = temp_config_path("persist");
        {
            let state = AppState::new(path.clone());
            let mut cfg = state.config.lock().unwrap();
            cfg.device_id = Some("dev_des_123456".to_string());
            cfg.device_token = Some("nav_tok_secret".to_string());
            cfg.execution_mode = "LOCAL_ONLY".to_string();
            state.persist(&cfg).expect("persist should succeed");
        }
        let reloaded = AppState::new(path.clone());
        let cfg = reloaded.config.lock().unwrap();
        let status = build_node_status(&cfg);
        assert!(status.paired);
        assert_eq!(status.device_id.as_deref(), Some("dev_des_123456"));
        assert_eq!(status.execution_mode, "LOCAL_ONLY");
        let _ = fs::remove_dir_all(path.parent().unwrap());
    }
}
