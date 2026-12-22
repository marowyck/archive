# 4. S3 for original files, SeaweedFS by default

**Status:** accepted

Original files go to any server that speaks S3. Docker Compose starts SeaweedFS.

**Why.** MinIO was the first choice, but its repository is archived and its images are no longer
published. SeaweedFS is Apache 2.0 and maintained. Archive only uses basic S3 operations, so AWS,
Garage or another server works by changing the settings.

**Downloads.** The storage server is not reachable from the browser. The API checks permission and
hands out a signed address that expires in minutes.
