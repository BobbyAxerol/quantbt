//! Bounded, typed, little-endian checkpoint codec. No pointers or code objects.
//!
//! Float values retain all bits. Maps sort their encoded keys so process-local
//! HashMap seeds do not change durable identity. This format is schema-specific;
//! it is not a general-purpose untrusted object deserializer.
use serde::Serialize;
use serde::de::{
    self, DeserializeOwned, DeserializeSeed, EnumAccess, IntoDeserializer, MapAccess, SeqAccess,
    VariantAccess, Visitor,
};
use serde::ser::{
    self, SerializeMap, SerializeSeq, SerializeStruct, SerializeStructVariant, SerializeTuple,
    SerializeTupleStruct, SerializeTupleVariant,
};
use std::fmt;

pub(crate) const MAX_BYTES: usize = 32 * 1024 * 1024;
const MAX_ITEMS: usize = 1_048_576;

#[derive(Debug)]
pub(crate) struct Error(String);
impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}
impl std::error::Error for Error {}
impl ser::Error for Error {
    fn custom<T: fmt::Display>(v: T) -> Self {
        Self(v.to_string())
    }
}
impl de::Error for Error {
    fn custom<T: fmt::Display>(v: T) -> Self {
        Self(v.to_string())
    }
}
fn fail(s: &str) -> Error {
    Error(s.to_owned())
}

pub(crate) fn encode<T: Serialize>(value: &T) -> Result<Vec<u8>, Error> {
    let mut e = Encoder(Vec::new());
    value.serialize(&mut e)?;
    Ok(e.0)
}
pub(crate) fn decode<T: DeserializeOwned>(bytes: &[u8]) -> Result<T, Error> {
    if bytes.len() > MAX_BYTES {
        return Err(fail("checkpoint byte limit exceeded"));
    }
    let mut d = Decoder {
        bytes,
        offset: 0,
        depth: 0,
        nodes: 2 * MAX_ITEMS,
    };
    let value = T::deserialize(&mut d)?;
    if d.offset != bytes.len() {
        return Err(fail("trailing checkpoint bytes"));
    }
    Ok(value)
}

pub(crate) fn sorted_set<S, T>(
    value: &std::collections::HashSet<T>,
    s: S,
) -> Result<S::Ok, S::Error>
where
    S: serde::Serializer,
    T: Serialize + Ord,
{
    let mut values = value.iter().collect::<Vec<_>>();
    values.sort_unstable();
    values.serialize(s)
}

struct Encoder(Vec<u8>);
impl Encoder {
    fn put(&mut self, bytes: &[u8]) -> Result<(), Error> {
        if bytes.len() > MAX_BYTES.saturating_sub(self.0.len()) {
            return Err(fail("checkpoint byte limit exceeded"));
        }
        self.0.extend_from_slice(bytes);
        Ok(())
    }
}
struct Compound<'a>(&'a mut Encoder);
struct Map<'a> {
    out: &'a mut Encoder,
    rows: Vec<(Vec<u8>, Vec<u8>)>,
    key: Option<Vec<u8>>,
    length: usize,
    bytes: usize,
}

macro_rules! scalar_write {
    ($($name:ident($ty:ty)),*) => {$ (fn $name(self,v:$ty)->Result<(),Error>{self.put(&v.to_le_bytes())})*};
}
impl<'a> ser::Serializer for &'a mut Encoder {
    type Ok = ();
    type Error = Error;
    type SerializeSeq = Compound<'a>;
    type SerializeTuple = Compound<'a>;
    type SerializeTupleStruct = Compound<'a>;
    type SerializeTupleVariant = Compound<'a>;
    type SerializeMap = Map<'a>;
    type SerializeStruct = Compound<'a>;
    type SerializeStructVariant = Compound<'a>;
    scalar_write!(
        serialize_i8(i8),
        serialize_i16(i16),
        serialize_i32(i32),
        serialize_i64(i64),
        serialize_i128(i128),
        serialize_u8(u8),
        serialize_u16(u16),
        serialize_u32(u32),
        serialize_u64(u64),
        serialize_u128(u128),
        serialize_f32(f32),
        serialize_f64(f64)
    );
    fn serialize_bool(self, v: bool) -> Result<(), Error> {
        self.put(&[u8::from(v)])
    }
    fn serialize_char(self, v: char) -> Result<(), Error> {
        self.serialize_u32(v as u32)
    }
    fn serialize_str(self, v: &str) -> Result<(), Error> {
        self.serialize_bytes(v.as_bytes())
    }
    fn serialize_bytes(self, v: &[u8]) -> Result<(), Error> {
        self.serialize_u64(v.len() as u64)?;
        self.put(v)
    }
    fn serialize_none(self) -> Result<(), Error> {
        self.put(&[0])
    }
    fn serialize_some<T: ?Sized + Serialize>(self, v: &T) -> Result<(), Error> {
        self.put(&[1])?;
        v.serialize(self)
    }
    fn serialize_unit(self) -> Result<(), Error> {
        Ok(())
    }
    fn serialize_unit_struct(self, _: &'static str) -> Result<(), Error> {
        Ok(())
    }
    fn serialize_unit_variant(self, _: &'static str, i: u32, _: &'static str) -> Result<(), Error> {
        self.serialize_u32(i)
    }
    fn serialize_newtype_struct<T: ?Sized + Serialize>(
        self,
        _: &'static str,
        v: &T,
    ) -> Result<(), Error> {
        v.serialize(self)
    }
    fn serialize_newtype_variant<T: ?Sized + Serialize>(
        self,
        _: &'static str,
        i: u32,
        _: &'static str,
        v: &T,
    ) -> Result<(), Error> {
        self.serialize_u32(i)?;
        v.serialize(self)
    }
    fn serialize_seq(self, n: Option<usize>) -> Result<Compound<'a>, Error> {
        let n = n.ok_or_else(|| fail("checkpoint sequence length required"))?;
        if n > MAX_ITEMS {
            return Err(fail("checkpoint item limit exceeded"));
        }
        self.serialize_u64(n as u64)?;
        Ok(Compound(self))
    }
    fn serialize_tuple(self, _: usize) -> Result<Compound<'a>, Error> {
        Ok(Compound(self))
    }
    fn serialize_tuple_struct(self, _: &'static str, _: usize) -> Result<Compound<'a>, Error> {
        Ok(Compound(self))
    }
    fn serialize_tuple_variant(
        self,
        _: &'static str,
        i: u32,
        _: &'static str,
        _: usize,
    ) -> Result<Compound<'a>, Error> {
        self.serialize_u32(i)?;
        Ok(Compound(self))
    }
    fn serialize_map(self, n: Option<usize>) -> Result<Map<'a>, Error> {
        let n = n.ok_or_else(|| fail("checkpoint map length required"))?;
        if n > MAX_ITEMS {
            return Err(fail("checkpoint item limit exceeded"));
        }
        Ok(Map {
            out: self,
            rows: Vec::new(),
            key: None,
            length: n,
            bytes: 0,
        })
    }
    fn serialize_struct(self, _: &'static str, _: usize) -> Result<Compound<'a>, Error> {
        Ok(Compound(self))
    }
    fn serialize_struct_variant(
        self,
        _: &'static str,
        i: u32,
        _: &'static str,
        _: usize,
    ) -> Result<Compound<'a>, Error> {
        self.serialize_u32(i)?;
        Ok(Compound(self))
    }
    fn is_human_readable(&self) -> bool {
        false
    }
}
macro_rules! compound {
    ($trait:ident,$method:ident) => {
        impl $trait for Compound<'_> {
            type Ok = ();
            type Error = Error;
            fn $method<T: ?Sized + Serialize>(&mut self, v: &T) -> Result<(), Error> {
                v.serialize(&mut *self.0)
            }
            fn end(self) -> Result<(), Error> {
                Ok(())
            }
        }
    };
}
compound!(SerializeSeq, serialize_element);
compound!(SerializeTuple, serialize_element);
compound!(SerializeTupleStruct, serialize_field);
compound!(SerializeTupleVariant, serialize_field);
macro_rules! structure {
    ($trait:ident) => {
        impl $trait for Compound<'_> {
            type Ok = ();
            type Error = Error;
            fn serialize_field<T: ?Sized + Serialize>(
                &mut self,
                _: &'static str,
                v: &T,
            ) -> Result<(), Error> {
                v.serialize(&mut *self.0)
            }
            fn end(self) -> Result<(), Error> {
                Ok(())
            }
        }
    };
}
structure!(SerializeStruct);
structure!(SerializeStructVariant);
impl SerializeMap for Map<'_> {
    type Ok = ();
    type Error = Error;
    fn serialize_key<T: ?Sized + Serialize>(&mut self, v: &T) -> Result<(), Error> {
        if self.key.is_some() {
            return Err(fail("unpaired checkpoint map key"));
        }
        let mut e = Encoder(Vec::new());
        v.serialize(&mut e)?;
        self.key = Some(e.0);
        Ok(())
    }
    fn serialize_value<T: ?Sized + Serialize>(&mut self, v: &T) -> Result<(), Error> {
        let key = self
            .key
            .take()
            .ok_or_else(|| fail("checkpoint map value without key"))?;
        let mut e = Encoder(Vec::new());
        v.serialize(&mut e)?;
        self.bytes = self
            .bytes
            .checked_add(key.len())
            .and_then(|n| n.checked_add(e.0.len()))
            .ok_or_else(|| fail("checkpoint size overflow"))?;
        if self.bytes > MAX_BYTES || self.rows.len() >= self.length {
            return Err(fail("checkpoint map limit exceeded"));
        }
        self.rows.push((key, e.0));
        Ok(())
    }
    fn end(mut self) -> Result<(), Error> {
        if self.key.is_some() || self.rows.len() != self.length {
            return Err(fail("checkpoint map length mismatch"));
        }
        self.rows.sort_unstable_by(|a, b| a.0.cmp(&b.0));
        serde::Serializer::serialize_u64(&mut *self.out, self.length as u64)?;
        for (k, v) in self.rows {
            self.out.put(&k)?;
            self.out.put(&v)?;
        }
        Ok(())
    }
}

struct Decoder<'de> {
    bytes: &'de [u8],
    offset: usize,
    depth: usize,
    nodes: usize,
}
impl<'de> Decoder<'de> {
    fn take(&mut self, n: usize) -> Result<&'de [u8], Error> {
        let end = self
            .offset
            .checked_add(n)
            .ok_or_else(|| fail("checkpoint offset overflow"))?;
        let b = self
            .bytes
            .get(self.offset..end)
            .ok_or_else(|| fail("truncated checkpoint"))?;
        self.offset = end;
        Ok(b)
    }
    fn count(&mut self) -> Result<usize, Error> {
        let n = u64::from_le_bytes(self.take(8)?.try_into().unwrap());
        let n = usize::try_from(n).map_err(|_| fail("checkpoint length overflow"))?;
        if n > MAX_ITEMS {
            return Err(fail("checkpoint item limit exceeded"));
        }
        Ok(n)
    }
    fn seq<V: Visitor<'de>>(&mut self, n: usize, v: V) -> Result<V::Value, Error> {
        if self.depth >= 128 || n > self.nodes {
            return Err(fail("checkpoint nesting/item limit exceeded"));
        }
        self.nodes -= n;
        self.depth += 1;
        let mut a = Access {
            d: self,
            left: n,
            map_value: false,
        };
        let value = v.visit_seq(&mut a)?;
        if a.left != 0 {
            return Err(fail("checkpoint sequence not consumed"));
        }
        self.depth -= 1;
        Ok(value)
    }
}
struct Access<'a, 'de> {
    d: &'a mut Decoder<'de>,
    left: usize,
    map_value: bool,
}
impl<'de> SeqAccess<'de> for &mut Access<'_, 'de> {
    type Error = Error;
    fn next_element_seed<T: DeserializeSeed<'de>>(
        &mut self,
        seed: T,
    ) -> Result<Option<T::Value>, Error> {
        if self.left == 0 {
            return Ok(None);
        }
        self.left -= 1;
        seed.deserialize(&mut *self.d).map(Some)
    }
    fn size_hint(&self) -> Option<usize> {
        Some(self.left.min(4096))
    }
}
impl<'de> MapAccess<'de> for &mut Access<'_, 'de> {
    type Error = Error;
    fn next_key_seed<T: DeserializeSeed<'de>>(
        &mut self,
        seed: T,
    ) -> Result<Option<T::Value>, Error> {
        if self.map_value {
            return Err(fail("unconsumed checkpoint map value"));
        }
        if self.left == 0 {
            return Ok(None);
        }
        self.map_value = true;
        seed.deserialize(&mut *self.d).map(Some)
    }
    fn next_value_seed<T: DeserializeSeed<'de>>(&mut self, seed: T) -> Result<T::Value, Error> {
        if !self.map_value {
            return Err(fail("checkpoint map value without key"));
        }
        self.map_value = false;
        self.left -= 1;
        seed.deserialize(&mut *self.d)
    }
    fn size_hint(&self) -> Option<usize> {
        Some(self.left.min(4096))
    }
}
macro_rules! scalar_read {
    ($($name:ident($ty:ty,$visit:ident)),*) => {$ (
        fn $name<V:Visitor<'de>>(self,v:V)->Result<V::Value,Error>{
            v.$visit(<$ty>::from_le_bytes(self.take(std::mem::size_of::<$ty>())?.try_into().unwrap()))
        })*};
}
impl<'de> de::Deserializer<'de> for &mut Decoder<'de> {
    type Error = Error;
    scalar_read!(
        deserialize_i8(i8, visit_i8),
        deserialize_i16(i16, visit_i16),
        deserialize_i32(i32, visit_i32),
        deserialize_i64(i64, visit_i64),
        deserialize_i128(i128, visit_i128),
        deserialize_u8(u8, visit_u8),
        deserialize_u16(u16, visit_u16),
        deserialize_u32(u32, visit_u32),
        deserialize_u64(u64, visit_u64),
        deserialize_u128(u128, visit_u128),
        deserialize_f32(f32, visit_f32),
        deserialize_f64(f64, visit_f64)
    );
    fn deserialize_any<V: Visitor<'de>>(self, _: V) -> Result<V::Value, Error> {
        Err(fail("typed checkpoint schema required"))
    }
    fn deserialize_bool<V: Visitor<'de>>(self, v: V) -> Result<V::Value, Error> {
        match self.take(1)?[0] {
            0 => v.visit_bool(false),
            1 => v.visit_bool(true),
            _ => Err(fail("invalid checkpoint bool")),
        }
    }
    fn deserialize_char<V: Visitor<'de>>(self, v: V) -> Result<V::Value, Error> {
        let n = u32::from_le_bytes(self.take(4)?.try_into().unwrap());
        v.visit_char(char::from_u32(n).ok_or_else(|| fail("invalid checkpoint char"))?)
    }
    fn deserialize_str<V: Visitor<'de>>(self, v: V) -> Result<V::Value, Error> {
        let n = self.count()?;
        v.visit_borrowed_str(
            std::str::from_utf8(self.take(n)?).map_err(|_| fail("invalid checkpoint utf8"))?,
        )
    }
    fn deserialize_string<V: Visitor<'de>>(self, v: V) -> Result<V::Value, Error> {
        self.deserialize_str(v)
    }
    fn deserialize_bytes<V: Visitor<'de>>(self, v: V) -> Result<V::Value, Error> {
        // Opaque bytes use the total byte bound, not the collection-item
        // budget. serialize_bytes already writes this exact length/raw wire.
        // Sequences, maps and strings keep their existing item limits.
        let n = u64::from_le_bytes(self.take(8)?.try_into().unwrap());
        let n = usize::try_from(n).map_err(|_| fail("checkpoint byte length overflow"))?;
        if n > MAX_BYTES {
            return Err(fail("checkpoint byte limit exceeded"));
        }
        v.visit_borrowed_bytes(self.take(n)?)
    }
    fn deserialize_byte_buf<V: Visitor<'de>>(self, v: V) -> Result<V::Value, Error> {
        self.deserialize_bytes(v)
    }
    fn deserialize_option<V: Visitor<'de>>(self, v: V) -> Result<V::Value, Error> {
        match self.take(1)?[0] {
            0 => v.visit_none(),
            1 => v.visit_some(self),
            _ => Err(fail("invalid checkpoint option")),
        }
    }
    fn deserialize_unit<V: Visitor<'de>>(self, v: V) -> Result<V::Value, Error> {
        v.visit_unit()
    }
    fn deserialize_unit_struct<V: Visitor<'de>>(
        self,
        _: &'static str,
        v: V,
    ) -> Result<V::Value, Error> {
        v.visit_unit()
    }
    fn deserialize_newtype_struct<V: Visitor<'de>>(
        self,
        _: &'static str,
        v: V,
    ) -> Result<V::Value, Error> {
        v.visit_newtype_struct(self)
    }
    fn deserialize_seq<V: Visitor<'de>>(self, v: V) -> Result<V::Value, Error> {
        let n = self.count()?;
        self.seq(n, v)
    }
    fn deserialize_tuple<V: Visitor<'de>>(self, n: usize, v: V) -> Result<V::Value, Error> {
        self.seq(n, v)
    }
    fn deserialize_tuple_struct<V: Visitor<'de>>(
        self,
        _: &'static str,
        n: usize,
        v: V,
    ) -> Result<V::Value, Error> {
        self.seq(n, v)
    }
    fn deserialize_map<V: Visitor<'de>>(self, v: V) -> Result<V::Value, Error> {
        let n = self.count()?;
        if self.depth >= 128 || n > self.nodes / 2 {
            return Err(fail("checkpoint nesting/item limit exceeded"));
        }
        self.nodes -= n * 2;
        self.depth += 1;
        let mut a = Access {
            d: self,
            left: n,
            map_value: false,
        };
        let result = v.visit_map(&mut a)?;
        if a.left != 0 || a.map_value {
            return Err(fail("checkpoint map not consumed"));
        }
        self.depth -= 1;
        Ok(result)
    }
    fn deserialize_struct<V: Visitor<'de>>(
        self,
        _: &'static str,
        fields: &'static [&'static str],
        v: V,
    ) -> Result<V::Value, Error> {
        self.seq(fields.len(), v)
    }
    fn deserialize_enum<V: Visitor<'de>>(
        self,
        _: &'static str,
        _: &'static [&'static str],
        v: V,
    ) -> Result<V::Value, Error> {
        if self.depth >= 128 {
            return Err(fail("checkpoint nesting limit exceeded"));
        }
        self.depth += 1;
        let result = v.visit_enum(Enum(&mut *self));
        self.depth -= 1;
        result
    }
    fn deserialize_identifier<V: Visitor<'de>>(self, v: V) -> Result<V::Value, Error> {
        self.deserialize_u32(v)
    }
    fn deserialize_ignored_any<V: Visitor<'de>>(self, _: V) -> Result<V::Value, Error> {
        Err(fail("checkpoint field cannot be skipped"))
    }
    fn is_human_readable(&self) -> bool {
        false
    }
}
struct Enum<'a, 'de>(&'a mut Decoder<'de>);
impl<'a, 'de> EnumAccess<'de> for Enum<'a, 'de> {
    type Error = Error;
    type Variant = Self;
    fn variant_seed<T: DeserializeSeed<'de>>(self, seed: T) -> Result<(T::Value, Self), Error> {
        let n = u32::from_le_bytes(self.0.take(4)?.try_into().unwrap());
        Ok((seed.deserialize(n.into_deserializer())?, self))
    }
}
impl<'de> VariantAccess<'de> for Enum<'_, 'de> {
    type Error = Error;
    fn unit_variant(self) -> Result<(), Error> {
        Ok(())
    }
    fn newtype_variant_seed<T: DeserializeSeed<'de>>(self, s: T) -> Result<T::Value, Error> {
        s.deserialize(self.0)
    }
    fn tuple_variant<V: Visitor<'de>>(self, n: usize, v: V) -> Result<V::Value, Error> {
        self.0.seq(n, v)
    }
    fn struct_variant<V: Visitor<'de>>(
        self,
        f: &'static [&'static str],
        v: V,
    ) -> Result<V::Value, Error> {
        self.0.seq(f.len(), v)
    }
}
