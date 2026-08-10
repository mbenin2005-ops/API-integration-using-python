import asyncio
import logging

from api_client import AsyncAPIClient, APIError, RetryableAPIError

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")


async def main() -> None:
    # Reads API_BASE_URL / API_KEY from environment by default,
    # or pass them explicitly: AsyncAPIClient(base_url=..., api_key=...)
    async with AsyncAPIClient() as client:
        try:
            resources = await client.list_resources()
            print("Resources:", resources)

            new_resource = await client.create_resource({"name": "Test Item", "value": 100})
            print("Created:", new_resource)

            if new_resource:
                resource_id = new_resource.get("id")

                updated = await client.update_resource(
                    resource_id, {"name": "Updated Item", "value": 150}
                )
                print("Updated:", updated)

                # Concurrent requests, e.g.:
                # a, b = await asyncio.gather(
                #     client.get_resource(resource_id),
                #     client.list_resources(),
                # )

                deleted = await client.delete_resource(resource_id)
                print("Deleted:", deleted)

        except (APIError, RetryableAPIError) as e:
            logging.error("API request failed: %s", e)


if __name__ == "__main__":
    asyncio.run(main())
