use serde::{Deserialize, Serialize};
use std::sync::Mutex;
use tauri::State;

#[derive(Debug, Clone, Serialize, Deserialize)]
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
}

#[derive(Debug, Serialize, Deserialize)]
pub struct NodeStatus {
    pub paired: bool,
    pub device_id: Option<String>,
    pub device_name: String,
    pub core_endpoint: String,
    pub execution_mode: String,
    pub app_version: String,
}

#[tauri::command]
fn get_node_status(state: State<AppState>) -> Result<NodeStatus, String> {
    let cfg = state.config.lock().map_err(|e| e.to_string())?;
    Ok(NodeStatus {
        paired: cfg.device_token.is_some() && cfg.device_id.is_some(),
        device_id: cfg.device_id.clone(),
        device_name: cfg.device_name.clone(),
        core_endpoint: cfg.core_endpoint.clone(),
        execution_mode: cfg.execution_mode.clone(),
        app_version: env!("CARGO_PKG_VERSION").to_string(),
    })
}

#[tauri::command]
fn set_device_credentials(
    device_id: String,
    device_token: String,
    state: State<AppState>,
) -> Result<(), String> {
    let mut cfg = state.config.lock().map_err(|e| e.to_string())?;
    cfg.device_id = Some(device_id);
    cfg.device_token = Some(device_token);
    Ok(())
}

#[tauri::command]
fn set_execution_mode(mode: String, state: State<AppState>) -> Result<(), String> {
    let mut cfg = state.config.lock().map_err(|e| e.to_string())?;
    cfg.execution_mode = mode;
    Ok(())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let initial_state = AppState {
        config: Mutex::new(DeviceConfig::default()),
    };

    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .manage(initial_state)
        .invoke_handler(tauri::generate_handler![
            get_node_status,
            set_device_credentials,
            set_execution_mode
        ])
        .run(tauri::generate_context!())
        .expect("error while running NAV desktop application");
}