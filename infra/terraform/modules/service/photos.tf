resource "aws_s3_bucket" "photos" {
  # Bucket names are shared by everybody on AWS, so the account number makes it ours
  bucket        = "questbank-photos-${var.env}-${data.aws_caller_identity.me.account_id}"
  force_destroy = var.may_be_destroyed
}

resource "aws_s3_bucket_public_access_block" "photos" {
  bucket                  = aws_s3_bucket.photos.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "photos" {
  bucket = aws_s3_bucket.photos.id

  rule {
    id     = "delete-old-photos"
    status = "Enabled"
    filter {
      prefix = "checks/" # never "places/": those are needed as long as the quest lives
    }
    expiration {
      days = 31 # our own job deletes after 30. This catches what it missed
    }
  }
}
