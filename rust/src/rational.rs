#![forbid(unsafe_code)]

use std::fmt;

pub const DIM_LEN: usize = 8;

/// 8-dimensional SI + Currency exponent vector: [L, M, T, I, Theta, N, J, Currency].
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct DimVector(pub [i32; DIM_LEN]);

impl DimVector {
    pub const ZERO: Self = Self([0; DIM_LEN]);

    pub fn add(self, rhs: Self) -> Result<Self, RationalError> {
        let mut out = [0i32; DIM_LEN];
        for (idx, slot) in out.iter_mut().enumerate() {
            *slot = self.0[idx]
                .checked_add(rhs.0[idx])
                .ok_or(RationalError::Overflow)?;
        }
        Ok(Self(out))
    }

    pub fn sub(self, rhs: Self) -> Result<Self, RationalError> {
        let mut out = [0i32; DIM_LEN];
        for (idx, slot) in out.iter_mut().enumerate() {
            *slot = self.0[idx]
                .checked_sub(rhs.0[idx])
                .ok_or(RationalError::Overflow)?;
        }
        Ok(Self(out))
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum RationalError {
    DivisionByZero,
    Overflow,
    DimensionMismatch,
}

impl fmt::Display for RationalError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::DivisionByZero => write!(f, "DIVISION_BY_ZERO"),
            Self::Overflow => write!(f, "OVERFLOW_BLACK"),
            Self::DimensionMismatch => write!(f, "DIMENSION_MISMATCH"),
        }
    }
}

/// Exact rational number with checked i128 arithmetic and normalized positive denominator.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ExactRational {
    pub num: i128,
    pub den: i128,
    pub dim: DimVector,
}

pub fn gcd_i128(mut a: i128, mut b: i128) -> Result<i128, RationalError> {
    a = a.checked_abs().ok_or(RationalError::Overflow)?;
    b = b.checked_abs().ok_or(RationalError::Overflow)?;
    while b != 0 {
        let r = a % b;
        a = b;
        b = r;
    }
    Ok(if a == 0 { 1 } else { a })
}

impl ExactRational {
    pub fn new(num: i128, den: i128, dim: DimVector) -> Result<Self, RationalError> {
        if den == 0 {
            return Err(RationalError::DivisionByZero);
        }
        let (n, d) = if den < 0 {
            (
                num.checked_neg().ok_or(RationalError::Overflow)?,
                den.checked_neg().ok_or(RationalError::Overflow)?,
            )
        } else {
            (num, den)
        };
        if n == 0 {
            return Ok(Self {
                num: 0,
                den: 1,
                dim,
            });
        }
        let g = gcd_i128(n, d)?;
        Ok(Self {
            num: n / g,
            den: d / g,
            dim,
        })
    }

    pub fn checked_add(self, rhs: Self) -> Result<Self, RationalError> {
        if self.dim != rhs.dim {
            return Err(RationalError::DimensionMismatch);
        }
        let g = gcd_i128(self.den, rhs.den)?;
        let a_scale = rhs.den / g;
        let b_scale = self.den / g;
        let lhs_term = self
            .num
            .checked_mul(a_scale)
            .ok_or(RationalError::Overflow)?;
        let rhs_term = rhs
            .num
            .checked_mul(b_scale)
            .ok_or(RationalError::Overflow)?;
        let num = lhs_term
            .checked_add(rhs_term)
            .ok_or(RationalError::Overflow)?;
        let den = self
            .den
            .checked_mul(a_scale)
            .ok_or(RationalError::Overflow)?;
        Self::new(num, den, self.dim)
    }

    pub fn checked_sub(self, rhs: Self) -> Result<Self, RationalError> {
        let neg_num = rhs.num.checked_neg().ok_or(RationalError::Overflow)?;
        self.checked_add(Self {
            num: neg_num,
            den: rhs.den,
            dim: rhs.dim,
        })
    }

    pub fn checked_mul(self, rhs: Self) -> Result<Self, RationalError> {
        let g1 = gcd_i128(self.num, rhs.den)?;
        let g2 = gcd_i128(rhs.num, self.den)?;
        let num = (self.num / g1)
            .checked_mul(rhs.num / g2)
            .ok_or(RationalError::Overflow)?;
        let den = (self.den / g2)
            .checked_mul(rhs.den / g1)
            .ok_or(RationalError::Overflow)?;
        let dim = self.dim.add(rhs.dim)?;
        Self::new(num, den, dim)
    }

    pub fn checked_div(self, rhs: Self) -> Result<Self, RationalError> {
        if rhs.num == 0 {
            return Err(RationalError::DivisionByZero);
        }
        let inv_dim = DimVector::ZERO.sub(rhs.dim)?;
        let inv = Self::new(rhs.den, rhs.num, inv_dim)?;
        self.checked_mul(inv)
    }

    pub fn checked_pow(self, exp: i32) -> Result<Self, RationalError> {
        if exp == 0 {
            return Ok(Self {
                num: 1,
                den: 1,
                dim: DimVector::ZERO,
            });
        }
        let (mut base, mut power) = if exp < 0 {
            if self.num == 0 {
                return Err(RationalError::DivisionByZero);
            }
            let neg_exp = exp.checked_neg().ok_or(RationalError::Overflow)?;
            (
                Self::new(self.den, self.num, DimVector::ZERO.sub(self.dim)?)?,
                neg_exp as u32,
            )
        } else {
            (self, exp as u32)
        };
        let mut acc = Self {
            num: 1,
            den: 1,
            dim: DimVector::ZERO,
        };
        while power > 0 {
            if power & 1 == 1 {
                acc = acc.checked_mul(base)?;
            }
            power >>= 1;
            if power > 0 {
                base = base.checked_mul(base)?;
            }
        }
        Ok(acc)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_exact_addition_homogeneity() {
        let m = DimVector([1, 0, 0, 0, 0, 0, 0, 0]);
        let s = DimVector([0, 0, 1, 0, 0, 0, 0, 0]);
        let a = ExactRational::new(1, 10, m).unwrap();
        let b = ExactRational::new(2, 10, m).unwrap();
        let sum = a.checked_add(b).unwrap();
        assert_eq!(sum, ExactRational::new(3, 10, m).unwrap());

        let c = ExactRational::new(1, 1, s).unwrap();
        assert_eq!(a.checked_add(c), Err(RationalError::DimensionMismatch));
    }

    #[test]
    fn test_i128_overflow_fails_closed() {
        let d = DimVector::ZERO;
        let a = ExactRational::new(1, i128::MAX, d).unwrap();
        let b = ExactRational::new(1, i128::MAX - 1, d).unwrap();
        assert_eq!(a.checked_add(b), Err(RationalError::Overflow));
    }

    #[test]
    fn test_mul_div_pow_dimensions() {
        let m = DimVector([1, 0, 0, 0, 0, 0, 0, 0]);
        let s = DimVector([0, 0, 1, 0, 0, 0, 0, 0]);
        let dist = ExactRational::new(10, 1, m).unwrap();
        let time = ExactRational::new(2, 1, s).unwrap();
        let vel = dist.checked_div(time).unwrap();
        assert_eq!(vel.num, 5);
        assert_eq!(vel.den, 1);
        assert_eq!(vel.dim, DimVector([1, 0, -1, 0, 0, 0, 0, 0]));

        let vel_sq = vel.checked_pow(2).unwrap();
        assert_eq!(vel_sq.num, 25);
        assert_eq!(vel_sq.dim, DimVector([2, 0, -2, 0, 0, 0, 0, 0]));
    }
}
