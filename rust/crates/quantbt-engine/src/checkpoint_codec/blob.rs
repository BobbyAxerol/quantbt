//! Explicit opaque byte fields. Vec<u8>'s default serde sequence wire is the
//! same length/raw bytes, but decoding it debits one node per byte.
use serde::{Deserializer, Serializer, de::Visitor};

pub(crate) fn serialize<S: Serializer>(bytes: &[u8], serializer: S) -> Result<S::Ok, S::Error> {
    serializer.serialize_bytes(bytes)
}
pub(crate) fn deserialize<'de, D: Deserializer<'de>>(decoder: D) -> Result<Vec<u8>, D::Error> {
    struct Bytes;
    impl Visitor<'_> for Bytes {
        type Value = Vec<u8>;
        fn expecting(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
            f.write_str("bounded opaque checkpoint bytes")
        }
        fn visit_borrowed_bytes<E: serde::de::Error>(self, value: &[u8]) -> Result<Vec<u8>, E> {
            Ok(value.to_vec())
        }
        fn visit_bytes<E: serde::de::Error>(self, value: &[u8]) -> Result<Vec<u8>, E> {
            Ok(value.to_vec())
        }
    }
    decoder.deserialize_bytes(Bytes)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::checkpoint_codec as codec;
    #[derive(serde::Serialize, serde::Deserialize)]
    struct Blob(#[serde(with = "super")] Vec<u8>);
    #[test]
    fn opaque_bytes_preserve_old_wire_and_are_bounded_by_bytes() {
        for n in [0, 1, 1_048_576] {
            let bytes = vec![9; n];
            let old = codec::encode(&bytes).unwrap();
            assert_eq!(codec::encode(&Blob(bytes.clone())).unwrap(), old);
            assert_eq!(codec::decode::<Blob>(&old).unwrap().0, bytes);
        }
        let large = Blob(vec![3; 4 * 1_048_576]);
        assert_eq!(
            codec::decode::<Blob>(&codec::encode(&large).unwrap())
                .unwrap()
                .0,
            large.0
        );
        let excessive = ((codec::MAX_BYTES as u64) + 1).to_le_bytes();
        assert!(codec::decode::<Blob>(&excessive).is_err());
        let truncated = 1024u64.to_le_bytes();
        assert!(codec::decode::<Blob>(&truncated).is_err());
        // This extension must not weaken the ordinary sequence-item limit.
        assert!(codec::encode(&vec![0u8; 1_048_577]).is_err());
    }
}
