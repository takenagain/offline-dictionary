use phrase_core::{Engine, Error};
use wasm_bindgen::prelude::*;

/// Every error it throws means that the pack is damaged or incomplete.
#[wasm_bindgen]
pub struct PhraseEngine(Engine);

#[wasm_bindgen]
impl PhraseEngine {
    #[wasm_bindgen(constructor)]
    pub fn new(manifest: &[u8], budget: usize) -> Result<PhraseEngine, JsError> {
        Engine::open(manifest, budget).map(Self).map_err(thrown)
    }

    pub fn check(&self, name: &str, stored: &[u8]) -> Result<(), JsError> {
        self.0.check(name, stored).map_err(thrown)
    }

    pub fn put(&mut self, name: &str, stored: &[u8]) -> Result<(), JsError> {
        self.0.put(name, stored).map_err(thrown)
    }

    /// JSON: `{"need":[…]}`, `{"total":…,"hits":[…],"credit":{…}}` or `{"error":"…"}` for a phrase that cannot be searched.
    pub fn search(&mut self, query: &str, limit: usize, offset: usize) -> Result<String, JsError> {
        match self.0.search(query, limit, offset) {
            Ok(step) => serde_json::to_string(&step).map_err(|e| JsError::new(&e.to_string())),
            Err(Error::Query(message)) => Ok(serde_json::json!({ "error": message }).to_string()),
            Err(e) => Err(thrown(e)),
        }
    }

    pub fn clear(&mut self) {
        self.0.clear()
    }
}

fn thrown(e: Error) -> JsError {
    JsError::new(&e.to_string())
}
